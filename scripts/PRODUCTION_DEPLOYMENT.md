# Production Deployment

Bu proje production ortamında `screen` ile değil, `systemd + gunicorn + nginx` ile çalıştırılmalıdır.

## 1. Gerekli paketler

```bash
sudo apt update
sudo apt install -y nginx
```

## 2. Virtualenv ve bağımlılıklar

```bash
cd /root/backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install gunicorn
```

## 3. Systemd servisini kur

```bash
sudo cp /root/backend/deploy/fikir-backend.service /etc/systemd/system/fikir-backend.service
sudo systemctl daemon-reload
sudo systemctl enable fikir-backend
sudo systemctl start fikir-backend
```

## 4. Servis durumunu kontrol et

```bash
sudo systemctl status fikir-backend
sudo journalctl -u fikir-backend -f
```

## 5. Nginx reverse proxy kur

```bash
sudo cp /root/backend/deploy/fikir-backend.nginx.conf /etc/nginx/sites-available/fikir-backend
sudo ln -s /etc/nginx/sites-available/fikir-backend /etc/nginx/sites-enabled/fikir-backend
sudo nginx -t
sudo systemctl reload nginx
```

## 6. SSL ekle

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d api.fikirogrencitoplulugu.org.tr
```

## 7. Günlük komutlar

```bash
sudo systemctl restart fikir-backend
sudo systemctl stop fikir-backend
sudo systemctl start fikir-backend
sudo journalctl -u fikir-backend -n 200
```

## Notlar

- `screen` ve `nohup python start_server.py` sadece geçici/debug kullanım içindir.
- Production'da doğrudan Flask development server çalıştırmayın.
- Backend artık `gunicorn.conf.py` ile yönetilmelidir.
