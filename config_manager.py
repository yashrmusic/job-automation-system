"""
Configuration Manager
Handles application configuration, company settings, and job templates.
"""

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class CompanySettings:
    """Settings for a company."""
    name: str
    default_location: str = "Delhi"
    job_titles: List[str] = field(default_factory=list)
    description_template: str = ""
    contact_email: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CompanySettings":
        return cls(**data)


@dataclass
class PlatformCredentials:
    """Credentials for a specific platform."""
    email: str
    password: str = ""
    chrome_profile: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AppConfig:
    """Main application configuration."""
    version: str = "1.0.0"
    debug_mode: bool = False
    log_retention_days: int = 30
    max_concurrent_tasks: int = 5
    headless_default: bool = True
    retry_attempts: int = 3
    retry_delay_seconds: int = 5


class ConfigManager:
    """
    Manages all application configurations.
    
    Handles loading/saving of:
    - Company configurations
    - Platform credentials (encrypted)
    - Application settings
    - Job templates
    """
    
    def __init__(self, base_dir: str = "."):
        self.base_dir = Path(base_dir)
        self.config_dir = self.base_dir / "config"
        self.data_dir = self.base_dir / "data"
        self.cookies_dir = self.base_dir / "cookies"
        self.logs_dir = self.base_dir / "logs"
        
        # Ensure directories exist
        self._ensure_directories()
        
        # File paths
        self.app_config_file = self.config_dir / "app_config.json"
        self.companies_file = self.config_dir / "companies.json"
        self.credentials_file = self.config_dir / "credentials.json"
        self.templates_file = self.config_dir / "templates.json"
    
    def _ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        for directory in [self.config_dir, self.data_dir, self.cookies_dir, self.logs_dir]:
            directory.mkdir(parents=True, exist_ok=True)
    
    def load_app_config(self) -> AppConfig:
        """Load application configuration."""
        if self.app_config_file.exists():
            with open(self.app_config_file, 'r') as f:
                data = json.load(f)
            return AppConfig(**data)
        return AppConfig()
    
    def save_app_config(self, config: AppConfig) -> None:
        """Save application configuration."""
        with open(self.app_config_file, 'w') as f:
            json.dump(asdict(config), f, indent=2)
    
    def load_companies(self) -> Dict[str, CompanySettings]:
        """Load all company configurations."""
        if self.companies_file.exists():
            with open(self.companies_file, 'r') as f:
                data = json.load(f)
            return {
                name: CompanySettings.from_dict(settings)
                for name, settings in data.items()
            }
        return {}
    
    def save_companies(self, companies: Dict[str, CompanySettings]) -> None:
        """Save all company configurations."""
        data = {
            name: company.to_dict()
            for name, company in companies.items()
        }
        with open(self.companies_file, 'w') as f:
            json.dump(data, f, indent=2)
    
    def load_credentials(self) -> Dict[str, Dict[str, PlatformCredentials]]:
        """
        Load platform credentials.
        
        Note: In production, this should use proper encryption.
        """
        if self.credentials_file.exists():
            with open(self.credentials_file, 'r') as f:
                data = json.load(f)
            return {
                platform: {
                    email: PlatformCredentials(**creds)
                    for email, creds in platform_creds.items()
                }
                for platform, platform_creds in data.items()
            }
        return {}
    
    def save_credentials(self, credentials: Dict[str, Dict[str, PlatformCredentials]]) -> None:
        """
        Save platform credentials.
        
        Note: In production, this should use proper encryption.
        """
        data = {
            platform: {
                email: creds.to_dict()
                for email, creds in platform_creds.items()
            }
            for platform, platform_creds in credentials.items()
        }
        with open(self.credentials_file, 'w') as f:
            json.dump(data, f, indent=2)
    
    def load_templates(self) -> Dict[str, str]:
        """Load message templates."""
        if self.templates_file.exists():
            with open(self.templates_file, 'r') as f:
                return json.load(f)
        return {}
    
    def save_templates(self, templates: Dict[str, str]) -> None:
        """Save message templates."""
        with open(self.templates_file, 'w') as f:
            json.dump(templates, f, indent=2)
    
    def get_cookie_path(self, platform: str, email: str) -> Path:
        """Get the path for storing platform cookies."""
        safe_email = email.replace("@", "_at_").replace(".", "_")
        return self.cookies_dir / f"{platform}_{safe_email}.json"
    
    def get_log_path(self, date: str) -> Path:
        """Get the path for log files."""
        return self.logs_dir / f"automation_{date}.log"


# Default configurations
DEFAULT_JOB_TEMPLATES = {
    "architecture_intern": """We are looking for talented Architecture Interns to join our team at {company_name}.

Requirements:
- Pursuing or completed B.Arch/M.Arch
- Proficiency in AutoCAD, SketchUp, Revit
- Strong design and visualization skills
- Excellent communication skills

What we offer:
- Hands-on project experience
- Mentorship from senior architects
- Stipend and performance bonuses
- Potential for full-time conversion

Location: {location}
Apply now to be part of innovative architectural projects!""",
    
    "junior_architect": """Join {company_name} as a Junior Architect!

We are seeking passionate architects to contribute to our diverse portfolio of projects.

Responsibilities:
- Collaborate on design development
- Prepare architectural drawings and documentation
- Participate in client meetings and presentations
- Coordinate with consultants and contractors

Requirements:
- B.Arch degree (0-2 years experience)
- Proficiency in design software (AutoCAD, Revit, 3ds Max)
- Strong portfolio demonstrating design ability
- Excellent problem-solving skills

Location: {location}
Salary: Competitive + Benefits

Apply today and grow your career with us!"""
}

DEFAULT_COMPANY_SETTINGS = {
    "default_location": "Delhi",
    "job_titles": [
        "Architecture Intern",
        "Junior Architect",
        "Design Intern",
        "Architectural Assistant"
    ]
}
