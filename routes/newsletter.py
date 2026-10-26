# -*- coding: utf-8 -*-
from flask import Blueprint, jsonify, request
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

def send_newsletter_welcome(email):
    """Bülten aboneliği için hoş geldin emaili gönder"""
    try:
        from backend.services.email_service import send_email_via_smtp
        
        subject = "📰 FİKİR Bülten - Aramıza Hoş Geldiniz!"
        html_content = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #e0e0e0; border-radius: 10px;">
            <h2 style="color: #1f4e3d; text-align: center;">FİKİR Bülten'e Hoş Geldiniz!</h2>
            <p>Merhaba,</p>
            <p>FİKİR bültenine başarıyla abone oldunuz. Artık en yeni bültenlerimiz, makalelerimiz ve duyurularımızdan anında haberdar olacaksınız.</p>
            <div style="background-color: #f9f9f9; padding: 15px; border-radius: 5px; margin: 20px 0;">
                <p style="margin: 0;"><strong>Abone olunan email:</strong> {email}</p>
            </div>
            <p>Aramıza katıldığınız için teşekkür ederiz.</p>
            <hr style="border: 0; border-top: 1px solid #eee; margin: 20px 0;">
            <p style="font-size: 12px; color: #888; text-align: center;">
                FİKİR Öğrenci Topluluğu<br>
                Bu email bülten aboneliğiniz sebebiyle gönderilmiştir.
            </p>
        </div>
        """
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
                token = generate_newsletter_token(sub.email)
                # Güvenli host URL al
                host_url = request.host_url if request else 'https://fikirogrencitoplulugu.org.tr/'
                unsubscribe_url = f"{host_url}api/newsletter/unsubscribe?token={token}"
                newsletter_url = f"https://fikirogrencitoplulugu.org.tr/newsletter/{newsletter.id}"
                
                subject = f"📰 Yeni Bülten: {newsletter.title}"
                date_str = newsletter.created_at.strftime('%d.%m.%Y') if newsletter.created_at else ''
                html_content = f"""
                <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #e0e0e0; border-radius: 10px;">
                    <div style="text-align: center; margin-bottom: 15px;">
                        <span style="background-color: #f59e0b; color: white; padding: 4px 12px; border-radius: 20px; font-size: 10px; font-weight: bold; text-transform: uppercase; letter-spacing: 1px;">{newsletter.category or 'Genel'}</span>
                    </div>
                    <h2 style="color: #1f4e3d; text-align: center; margin-top: 10px; margin-bottom: 10px;">{newsletter.title}</h2>
                    <div style="text-align: center; color: #888; font-size: 11px; margin-bottom: 25px; border-bottom: 1px solid #f0f0f0; padding-bottom: 15px;">
                        <span>📅 {date_str}</span> &nbsp;&nbsp;|&nbsp;&nbsp; <span>👤 {newsletter.author or 'Fikir Topluluğu'}</span>
                    </div>
                    <div style="margin: 20px 0; color: #444; line-height: 1.6; font-size: 15px;">
                        {newsletter.content[:400] if newsletter.content else ''}...
                    </div>
                    <div style="text-align: center; margin: 35px 0;">
                        <a href="{newsletter_url}" style="background-color: #1f4e3d; color: white; padding: 12px 30px; text-decoration: none; border-radius: 8px; font-weight: bold; font-size: 14px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">Devamını Oku</a>
                    </div>
                    <hr style="border: 0; border-top: 1px solid #eee; margin: 25px 0;">
                    <p style="font-size: 11px; color: #999; text-align: center; line-height: 1.5;">
                        <strong>FİKİR Öğrenci Topluluğu</strong><br>
                        Bu e-postayı bülten aboneliğiniz kapsamında alıyorsunuz.<br>
                        Web'de görüntüle: <a href="{newsletter_url}" style="color: #1f4e3d; text-decoration: none;">{newsletter_url}</a><br><br>
                        <a href="{unsubscribe_url}" style="color: #cc0000; text-decoration: none; font-weight: bold;">Abonelikten Ayrıl</a>
                    </p>
                </div>
                """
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
