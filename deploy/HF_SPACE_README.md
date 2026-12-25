---
title: FIKIR Backend API
emoji: 🕌
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# FİKİR Backend API (Hugging Face Docker Space)

- **Runtime:** Flask + Gunicorn on port `7860`
- **Database:** Neon Free PostgreSQL (`DATABASE_URL` Space Secret)
- **Media CDN:** Private Hugging Face Dataset `veysitasci/backend-uploads` (`HF_TOKEN` Space Secret)
- **Keep-Alive:** Pinged every 12 hours via GitHub Actions (`/api/system/keep-alive`) to stay awake 24/7
