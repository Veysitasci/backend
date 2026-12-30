# -*- coding: utf-8 -*-
from flask import Blueprint, jsonify, request
from backend.services.mail_brand import FIKIR, uses_brand
from backend.models.newsletter import Newsletter, NewsletterSubscriber
from backend.extensions import db
from backend.services.email_service import log_mail # Helper for logging

newsletter_bp = Blueprint('newsletter', __name__)

# ... existing routes ...

@newsletter_bp.route('/subscribe', methods=['POST'])
def subscribe():
    """Bültene abone ol"""
    try:
        data = request.json
        email = data.get('email')
        
        if not email:
            return jsonify({'error': 'Email adresi gerekli'}), 400
            
        # Email formatı kontrolü
        import re
        if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
            return jsonify({'error': 'Geçersiz email adresi'}), 400
            
        # Mevcut aboneyi kontrol et
        existing = NewsletterSubscriber.query.filter_by(email=email).first()
        if existing:
            if existing.is_active:
                return jsonify({'message': 'Zaten abonesiniz'}), 200
            else:
                existing.is_active = True
                existing.subscribed_at = db.func.now()
                db.session.commit()
                # Hoş geldin emaili gönder (re-subscribe)
                send_newsletter_welcome(email)
                return jsonify({'message': 'Aboneliğiniz tekrar aktif edildi'}), 200
                
        # Yeni abone oluştur
        subscriber = NewsletterSubscriber(email=email)
        db.session.add(subscriber)
        db.session.commit()
        
        # Hoş geldin emaili gönder
        send_newsletter_welcome(email)
        
        return jsonify({'message': 'Başarıyla abone oldunuz'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@uses_brand(FIKIR)
def send_newsletter_welcome(email):
    """Bülten aboneliği için hoş geldin emaili gönder"""
    try:
        from backend.services.email_service import send_email_via_smtp, _get_public_base_url
        from backend.services.email_templates import email_key_value_table, email_paragraph, render_email_layout

        token = generate_newsletter_token(email)
        unsubscribe_url = f"{_get_public_base_url()}/api/newsletter/unsubscribe?token={token}"

        subject = "FİKİR Bülten aboneliğiniz onaylandı"
        html_content = render_email_layout(
            title="FİKİR Bülten'e hoş geldiniz",
            preheader="Bülten aboneliğiniz aktif edildi.",
            badge="Bülten",
            badge_tone="brand",
            body_blocks=[
                email_paragraph("Merhaba,"),
                email_paragraph(
                    "FİKİR Bülten'e başarıyla abone oldunuz. Yeni yazılarımız, bültenlerimiz ve topluluk duyurularımız yayınlandığında size ulaştıracağız."
                ),
                email_key_value_table(
                    [("Abone adresi", email)],
                    mono_keys={"Abone adresi"},
                ),
            ],
            unsubscribe_url=unsubscribe_url,
            unsubscribe_label="Bülten aboneliğinden ayrıl",
        )
        send_email_via_smtp(email, subject, html_content)
    except Exception as e:
        log_mail('ERROR', 'Newsletter welcome email failed', {'email': email, 'error': str(e)})

@newsletter_bp.route('/unsubscribe', methods=['GET'])
def newsletter_unsubscribe():
    """Bülten aboneliğinden çık (Token tabanlı)"""
    token = request.args.get('token')
    if not token:
        return jsonify({'error': 'Geçersiz istek'}), 400
    
    try:
        from backend.config import Config
        import jwt
        payload = jwt.decode(token, Config.SECRET_KEY, algorithms=["HS256"])
        email = payload.get('email')
        
        if not email:
            return jsonify({'error': 'Geçersiz token'}), 400
            
        subscriber = NewsletterSubscriber.query.filter_by(email=email).first()
        if not subscriber:
            return jsonify({'error': 'Abone bulunamadı'}), 404
            
        subscriber.is_active = False
        subscriber.unsubscribed_at = db.func.now()
        db.session.commit()
        
        return jsonify({'message': 'Bülten aboneliğinden başarıyla çıktınız'}), 200
    except jwt.ExpiredSignatureError:
        return jsonify({'error': 'Bağlantı süresi dolmuş'}), 400
    except Exception as e:
        return jsonify({'error': 'Bir hata oluştu'}), 500

def generate_newsletter_token(email):
    """Abonelikten çıkış için JWT token üret"""
    from backend.config import Config
    import jwt
    from datetime import datetime, timedelta
    payload = {
        'email': email,
        'exp': datetime.utcnow() + timedelta(days=365) # Uzun süreli token
    }
    return jwt.encode(payload, Config.SECRET_KEY, algorithm="HS256")

@uses_brand(FIKIR)
def notify_all_subscribers(newsletter):
    """Tüm aktif abonelere yeni bülteni gönder"""
    from backend.services.email_service import send_email_via_smtp
    import traceback
    
    try:
        subscribers = NewsletterSubscriber.query.filter_by(is_active=True).all()
        
        if not subscribers:
            log_mail('INFO', 'No active subscribers to notify', {'newsletter_id': newsletter.id})
            return
            
        for sub in subscribers:
            try:
                from backend.services.email_service import _get_public_base_url, student_site_action
                from backend.services.email_templates import email_paragraph, render_email_layout

                token = generate_newsletter_token(sub.email)
                unsubscribe_url = f"{_get_public_base_url()}/api/newsletter/unsubscribe?token={token}"

                subject = f"FİKİR Bülten: {newsletter.title}"
                date_str = newsletter.created_at.strftime('%d.%m.%Y') if newsletter.created_at else ''
                author_str = newsletter.author or 'FİKİR Topluluğu'
                meta_parts = [p for p in (date_str, author_str) if p]
                subtitle = " / ".join(meta_parts) if meta_parts else None
                excerpt_raw = (newsletter.content or "").strip()
                read_more = student_site_action("Devamını oku", f"/newsletter/{newsletter.id}")
                # Yazının tamamına gidecek bir sayfa yoksa metin kesilmeden gönderilir
                shorten = read_more and len(excerpt_raw) > 400
                excerpt = f"{excerpt_raw[:400].rstrip()}…" if shorten else excerpt_raw

                html_content = render_email_layout(
                    title=newsletter.title,
                    subtitle=subtitle,
                    preheader=excerpt[:120] if excerpt else newsletter.title,
                    badge=newsletter.category or 'Bülten',
                    badge_tone="brand",
                    body_blocks=[
                        email_paragraph(excerpt) if excerpt else "",
                    ],
                    primary_action=read_more,
                    footer_note="Bu e-postayı FİKİR Bülten aboneliğiniz kapsamında alıyorsunuz.",
                    unsubscribe_url=unsubscribe_url,
                    unsubscribe_label="Abonelikten ayrıl",
                )
                send_email_via_smtp(sub.email, subject, html_content)
            except Exception as e:
                log_mail('ERROR', 'Individual newsletter email failed', {
                    'email': sub.email, 
                    'newsletter_id': newsletter.id,
                    'error': str(e)
                })
                continue
    except Exception as e:
        log_mail('ERROR', 'notify_all_subscribers failed', {
            'newsletter_id': newsletter.id,
            'error': str(e),
            'traceback': traceback.format_exc()
        })
@newsletter_bp.route('/', methods=['GET'])
def get_newsletters():
    """Tüm bültenleri getir. ?all=true ile yayınlanmamışlar dahil"""
    try:
        show_all = request.args.get('all', 'false').lower() == 'true'
        query = Newsletter.query
        if not show_all:
            query = query.filter_by(is_published=True)
        query = query.order_by(Newsletter.created_at.desc())
        newsletters = query.all()
        return jsonify([n.to_dict() for n in newsletters])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@newsletter_bp.route('/subscribers', methods=['GET'])
def get_subscribers():
    """Tüm bülten abonelerini listele (admin)"""
    try:
        active_only = request.args.get('active', 'false').lower() == 'true'
        query = NewsletterSubscriber.query
        if active_only:
            query = query.filter_by(is_active=True)
        query = query.order_by(NewsletterSubscriber.subscribed_at.desc())
        subscribers = query.all()
        
        total_active = NewsletterSubscriber.query.filter_by(is_active=True).count()
        total_inactive = NewsletterSubscriber.query.filter_by(is_active=False).count()
        
        return jsonify({
            'subscribers': [s.to_dict() for s in subscribers],
            'stats': {
                'total': len(subscribers),
                'active': total_active,
                'inactive': total_inactive
            }
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@newsletter_bp.route('/subscribers/<int:subscriber_id>', methods=['DELETE'])
def delete_subscriber(subscriber_id):
    """Aboneyi sil (admin)"""
    try:
        subscriber = NewsletterSubscriber.query.get_or_404(subscriber_id)
        db.session.delete(subscriber)
        db.session.commit()
        return jsonify({'message': 'Abone silindi'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@newsletter_bp.route('/<int:newsletter_id>', methods=['GET'])
def get_newsletter(newsletter_id):
    """Tek bir bülten detayı getir"""
    try:
        newsletter = Newsletter.query.get_or_404(newsletter_id)
        return jsonify(newsletter.to_dict())
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@newsletter_bp.route('/', methods=['POST'])
def create_newsletter():
    """Yeni bülten oluştur"""
    try:
        import logging
        logger = logging.getLogger(__name__)
        
        data = request.json
        logger.info(f"📨 Newsletter create started - title: {data.get('title', 'N/A')}")
        
        is_published = data.get('isPublished', data.get('is_published', True))
        
        # Image boyutunu kontrol et
        image_data = data.get('image')
        if image_data:
            image_len = len(image_data) if isinstance(image_data, str) else len(str(image_data))
            logger.info(f"📸 Image size: {image_len} chars")
            if image_len > 5000000:  # 5MB
                logger.warning(f"⚠️ Image too large: {image_len} chars")
        
        newsletter = Newsletter(
            title=data.get('title'),
            content=data.get('content'),
            author=data.get('author'),
            category=data.get('category', 'Genel'),
            image=image_data,
            is_published=is_published,
            is_featured=data.get('isFeatured', data.get('is_featured', False))
        )
        
        logger.info("💾 Adding to session...")
        db.session.add(newsletter)
        
        logger.info("🔄 Committing...")
        db.session.commit()
        logger.info(f"✅ Newsletter created with ID: {newsletter.id}")
        
        # Eğer yayınlandıysa abonelere haber ver (hata olursa logla ama başarılı dön)
        if is_published:
            logger.info("📧 Notifying subscribers...")
            try:
                notify_all_subscribers(newsletter)
            except Exception as notify_error:
                logger.error(f"❌ Notification failed: {notify_error}")
                log_mail('ERROR', 'Newsletter notification failed after create', {
                    'newsletter_id': newsletter.id,
                    'error': str(notify_error)
                })
            
        return jsonify(newsletter.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        import traceback
        logger.error(f"💥 Newsletter create failed: {e}")
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e), 'traceback': traceback.format_exc()}), 500

@newsletter_bp.route('/<int:newsletter_id>', methods=['PUT'])
def update_newsletter(newsletter_id):
    """Bülten güncelle"""
    try:
        newsletter = Newsletter.query.get_or_404(newsletter_id)
        data = request.json
        
        was_published = newsletter.is_published
        is_published = data.get('isPublished', data.get('is_published', newsletter.is_published))
        
        newsletter.title = data.get('title', newsletter.title)
        newsletter.content = data.get('content', newsletter.content)
        newsletter.author = data.get('author', newsletter.author)
        newsletter.category = data.get('category', newsletter.category)
        newsletter.image = data.get('image', newsletter.image)
        newsletter.is_published = is_published
        newsletter.is_featured = data.get('isFeatured', data.get('is_featured', newsletter.is_featured))
        
        db.session.commit()
        
        # Eğer önceden yayınlanmamışsa ve şimdi yayınlandıysa abonelere haber ver
        if not was_published and is_published:
            notify_all_subscribers(newsletter)
            
        return jsonify(newsletter.to_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@newsletter_bp.route('/<int:newsletter_id>', methods=['DELETE'])
def delete_newsletter(newsletter_id):
    """Bülten sil"""
    try:
        newsletter = Newsletter.query.get_or_404(newsletter_id)
        db.session.delete(newsletter)
        db.session.commit()
        return jsonify({'message': 'Bülten silindi'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
