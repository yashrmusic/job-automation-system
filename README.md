"""
Job Automation System - World Class Edition
Complete README Documentation
"""

# Job Automation System 🚀

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Flask](https://img.shields.io/badge/flask-2.3+-green.svg)](https://flask.palletsprojects.com/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A comprehensive, world-class job automation platform that streamlines recruitment by automating job postings across LinkedIn, Internshala, and Naukri.com. Built with modern web technologies, enterprise-grade security, and a beautiful user interface.

![Dashboard Preview](static/images/dashboard-preview.png)

## ✨ Features

### Core Features
- **🤖 Multi-Platform Automation**: Post jobs to LinkedIn, Internshala, and Naukri simultaneously
- **📅 Smart Scheduling**: Set up recurring job posts with cron expressions
- **📊 Analytics Dashboard**: Track views, applications, and conversion rates
- **👥 Applicant Tracking**: Centralized candidate management system
- **📝 Job Templates**: Create reusable templates for faster posting
- **🔒 Enterprise Security**: Password hashing, JWT tokens, rate limiting, CSRF protection
- **📧 Email Notifications**: Automated emails for applicants and team members

### Advanced Features
- **🔄 Batch Operations**: Create/update multiple jobs at once
- **🎯 Smart Filters**: Filter and search jobs and applicants
- **📈 Performance Metrics**: Platform-wise analytics and insights
- **🔐 Credential Management**: Secure storage of platform credentials
- **⚡ Real-time Updates**: Live notifications and task status
- **🎨 Modern UI**: Beautiful, responsive interface with dark mode support

## 🏗️ Architecture

```
Job Automation System
├── 🎨 Frontend (HTML/CSS/JS)
│   ├── Bootstrap 5
│   ├── Chart.js
│   ├── Font Awesome
│   └── Custom CSS/JS
├── 🔧 Backend (Flask)
│   ├── RESTful API
│   ├── Authentication (JWT + Sessions)
│   ├── Database (SQLAlchemy)
│   └── Email Service
├── 🤖 Automation Engines
│   ├── LinkedIn Engine
│   ├── Internshala Engine
│   └── Naukri Engine
└── 📊 Database (SQLite/PostgreSQL)
    ├── Users & Authentication
    ├── Jobs & Applicants
    ├── Templates & Credentials
    └── Analytics & Logs
```

## 🚀 Quick Start

### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)
- Modern web browser
- (Optional) PostgreSQL database

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/yourusername/job-automation-system.git
cd job-automation-system
```

2. **Create virtual environment**
```bash
python -m venv venv

# On Windows
venv\Scripts\activate

# On macOS/Linux
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Set up environment variables**
```bash
# Create .env file
cp .env.example .env

# Edit .env with your settings
SECRET_KEY=your-secret-key-here
DATABASE_URL=sqlite:///job_automation.db
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password
```

5. **Initialize database**
```bash
python -c "from app import app, db; app.app_context().push(); db.create_all()"
```

6. **Run the application**
```bash
python app.py
```

7. **Open in browser**
```
http://localhost:5000
```

## 📖 Usage Guide

### 1. Getting Started
1. Register a new account
2. Add your company details
3. Configure platform credentials (LinkedIn, Internshala, Naukri)
4. Create your first job posting

### 2. Creating Jobs
1. Navigate to "Jobs" → "Create Job"
2. Fill in job details (title, description, requirements)
3. Select target platforms
4. Save as draft or post immediately

### 3. Automation
1. Set up scheduled jobs for recurring postings
2. Use templates for faster job creation
3. Enable auto-close for expired jobs
4. Monitor automation tasks in real-time

### 4. Managing Applicants
1. View all applicants in the dashboard
2. Update candidate status (New → Screening → Interview → Hired)
3. Send messages to candidates
4. Track applicant sources

### 5. Analytics
1. View dashboard for key metrics
2. Analyze platform performance
3. Track job views and applications
4. Export reports

## 🔌 API Reference

### Authentication
- `POST /login` - User login
- `POST /register` - User registration
- `POST /logout` - User logout
- `POST /forgot-password` - Password reset request

### Jobs
- `GET /api/jobs` - List all jobs
- `POST /api/jobs` - Create new job
- `GET /api/jobs/<id>` - Get job details
- `PUT /api/jobs/<id>` - Update job
- `DELETE /api/jobs/<id>` - Delete job
- `POST /api/jobs/<id>/post` - Post to platforms
- `POST /api/jobs/<id>/close` - Close job
- `POST /api/jobs/batch` - Batch create jobs

### Applicants
- `GET /api/applicants` - List applicants
- `GET /api/applicants/<id>` - Get applicant details
- `PUT /api/applicants/<id>` - Update applicant
- `POST /api/applicants/<id>/message` - Send message
- `POST /api/applicants/batch-update` - Batch update

### Companies
- `GET /api/companies` - List companies
- `POST /api/companies` - Create company
- `PUT /api/companies/<id>` - Update company

### Templates
- `GET /api/templates` - List templates
- `POST /api/templates` - Create template
- `POST /api/templates/<id>/apply` - Apply template

### Credentials
- `GET /api/credentials` - List credentials
- `POST /api/credentials` - Add credential
- `DELETE /api/credentials/<id>` - Remove credential

### Analytics
- `GET /api/analytics/dashboard` - Dashboard stats
- `GET /api/analytics/jobs` - Job analytics

## 🔒 Security Features

- **Password Security**: PBKDF2 with SHA256 hashing
- **Session Management**: Secure cookies with HttpOnly
- **CSRF Protection**: Token-based validation
- **Rate Limiting**: API endpoint throttling
- **Input Validation**: Server-side validation
- **XSS Protection**: Content Security Policy headers
- **SQL Injection Prevention**: SQLAlchemy ORM
- **Secure Headers**: HSTS, X-Frame-Options, etc.

## 🧪 Testing

Run the comprehensive test suite:

```bash
# Run all tests
pytest test_app.py -v

# Run specific test class
pytest test_app.py::TestAuthentication -v

# Run with coverage
pytest test_app.py --cov=app --cov-report=html
```

## 🚀 Deployment

### Production Checklist
- [ ] Set `FLASK_ENV=production`
- [ ] Use strong `SECRET_KEY`
- [ ] Configure production database (PostgreSQL)
- [ ] Set up SSL/TLS certificates
- [ ] Configure email service
- [ ] Set up log rotation
- [ ] Configure backup strategy
- [ ] Set up monitoring

### Docker Deployment
```bash
# Build Docker image
docker build -t job-automation .

# Run container
docker run -p 5000:5000 -d job-automation
```

### Heroku Deployment
```bash
# Login to Heroku
heroku login

# Create app
heroku create your-app-name

# Add PostgreSQL
heroku addons:create heroku-postgresql:hobby-dev

# Deploy
git push heroku main
```

## 📚 Documentation

- [User Guide](docs/USER_GUIDE.md)
- [API Documentation](docs/API.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- [Security Guide](docs/SECURITY.md)
- [Contributing Guide](CONTRIBUTING.md)

## 🤝 Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [Flask](https://flask.palletsprojects.com/) - Web framework
- [SQLAlchemy](https://www.sqlalchemy.org/) - ORM
- [Bootstrap](https://getbootstrap.com/) - UI framework
- [Chart.js](https://www.chartjs.org/) - Charts
- [Font Awesome](https://fontawesome.com/) - Icons

## 📞 Support

- 📧 Email: support@jobautosystem.com
- 🐛 Issues: [GitHub Issues](https://github.com/yourusername/job-automation-system/issues)
- 💬 Discussions: [GitHub Discussions](https://github.com/yourusername/job-automation-system/discussions)

## 🗺️ Roadmap

- [ ] AI-powered job description generation
- [ ] Resume parsing and scoring
- [ ] Interview scheduling integration
- [ ] Mobile app (iOS/Android)
- [ ] Chrome extension
- [ ] Multi-language support
- [ ] Advanced analytics with ML
- [ ] Webhook integrations
- [ ] Slack/Teams notifications
- [ ] Video interview platform integration

---

**Built with ❤️ by the Job Automation System Team**

⭐ Star us on GitHub — it helps!
