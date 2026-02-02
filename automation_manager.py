"""
Automation Manager for Job Posting Platforms
Manages automation tasks across LinkedIn, Internshala, and Naukri platforms.
"""

import asyncio
import sys
import traceback
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Protocol


class Platform(Enum):
    """Supported job platforms."""
    LINKEDIN = "linkedin"
    INTERNSHALA = "internshala"
    NAUKRI = "naukri"


class Action(Enum):
    """Supported automation actions."""
    INVITE_APPLICANTS = "invite_applicants"
    POST_JOB = "post_job"
    CLOSE_DEAD_JOBS = "close_dead_jobs"
    MAINTAIN_ACTIVE_JOB = "maintain_active_job"
    LOGIN_ONLY = "login_only"
    CHECK_COOKIES = "check_cookies"
    DELETE_JOBS = "delete_jobs"


@dataclass
class JobConfig:
    """Configuration for job posting."""
    title: str
    location: str
    description: str
    type: Optional[str] = None


@dataclass
class CompanyConfig:
    """Configuration for a company."""
    name: str
    default_location: str = "Delhi"
    job_titles: List[str] = None
    
    def __post_init__(self):
        if self.job_titles is None:
            self.job_titles = []


class BaseEngine(Protocol):
    """Protocol defining the interface for platform engines."""
    log: Callable[[str], None]
    
    async def run_invite_applicants(self, headless: bool = True) -> None:
        ...
    
    async def run_post_job(self, headless: bool = True, job_config: Optional[Dict] = None, 
                          company_config: Optional[Dict] = None) -> None:
        ...
    
    async def run_close_jobs(self, headless: bool = True) -> Dict[str, Any]:
        ...
    
    async def run_delete_jobs(self, headless: bool = True) -> None:
        ...
    
    async def run_login(self, headless: bool = False) -> None:
        ...
    
    async def run_check_cookies(self, headless: bool = True) -> None:
        ...


class AutomationManager:
    """
    Manages automation tasks across multiple job platforms.
    
    Features:
    - Cross-platform job posting and management
    - Applicant invitation automation
    - Session and cookie management
    - Comprehensive logging and error tracking
    """
    
    def __init__(self, job_logs: Dict[str, List[str]], active_tasks: Dict[str, Any], base_dir: str):
        self.job_logs = job_logs
        self.active_tasks = active_tasks
        self.base_dir = base_dir
        self._setup_imports()
    
    def _setup_imports(self) -> None:
        """Lazy import engines to handle missing dependencies gracefully."""
        self._engines: Dict[Platform, Any] = {}
        self._import_errors: List[str] = []
        
        try:
            from linkedin_engine import LinkedInEngine
            self._engines[Platform.LINKEDIN] = LinkedInEngine
        except ImportError as e:
            self._import_errors.append(f"LinkedIn engine not available: {e}")
        
        try:
            from internshala_engine import InternshalaEngine
            self._engines[Platform.INTERNSHALA] = InternshalaEngine
        except ImportError as e:
            self._import_errors.append(f"Internshala engine not available: {e}")
        
        try:
            from naukri_engine import NaukriEngine
            self._engines[Platform.NAUKRI] = NaukriEngine
        except ImportError as e:
            self._import_errors.append(f"Naukri engine not available: {e}")
    
    def _get_engine_class(self, platform: Platform) -> Any:
        """Get engine class for a platform, raising error if not available."""
        if platform not in self._engines:
            raise ImportError(
                f"Engine for {platform.value} is not available. "
                f"Import errors: {self._import_errors}"
            )
        return self._engines[platform]
    
    def _create_logger(self, email: str, platform: Platform) -> Callable[[str], None]:
        """Create a custom logger for the given email and platform."""
        if email not in self.job_logs:
            self.job_logs[email] = []
        
        def custom_log(msg: str) -> None:
            timestamp = datetime.now().strftime("%H:%M:%S")
            # Remove emoji characters to avoid Windows console encoding issues
            msg_clean = msg.encode("ascii", "ignore").decode("ascii")
            log_entry = f"[{timestamp}] {msg_clean}"
            self.job_logs[email].append(log_entry)
            
            try:
                formatted_msg = f"[{platform.value.upper()}] {log_entry}\n"
                if sys.platform == 'win32':
                    # Write directly to stdout buffer with utf-8 encoding
                    sys.stdout.buffer.write(formatted_msg.encode('utf-8', 'ignore'))
                    sys.stdout.buffer.flush()
                else:
                    print(formatted_msg, end='')
            except (UnicodeEncodeError, AttributeError, UnicodeDecodeError):
                # Final fallback - pure ascii
                safe_entry = formatted_msg.encode('ascii', 'ignore').decode('ascii')
                print(safe_entry, end='')
        
        return custom_log
    
    def _build_job_config(self, platform: Platform, company_config: CompanyConfig) -> Dict[str, Any]:
        """Build job configuration based on platform and company settings."""
        base_config = {
            "title": company_config.job_titles[0] if company_config.job_titles else "Job Position",
            "location": company_config.default_location,
            "description": f"Join {company_config.name}!"
        }
        
        platform_configs = {
            Platform.INTERNSHALA: {
                **base_config,
                "type": "internship",
                "title": company_config.job_titles[0] if company_config.job_titles else "Architecture Intern"
            },
            Platform.NAUKRI: {
                **base_config,
                "title": company_config.job_titles[0] if company_config.job_titles else "Architect"
            }
        }
        
        return platform_configs.get(platform, base_config)
    
    async def _execute_linkedin_action(
        self, 
        engine: BaseEngine, 
        action: Action, 
        headless: bool, 
        company_config: CompanyConfig
    ) -> None:
        """Execute LinkedIn-specific actions."""
        if action == Action.INVITE_APPLICANTS:
            await engine.run_invite_applicants(headless=headless)
        
        elif action == Action.POST_JOB:
            await engine.run_post_job(headless=headless, company_config=company_config.__dict__)
        
        elif action == Action.CLOSE_DEAD_JOBS:
            await engine.run_close_jobs(headless=headless)
        
        elif action == Action.MAINTAIN_ACTIVE_JOB:
            engine.log("PHASE 1: Auditing current jobs...")
            audit_stats = await engine.run_close_jobs(headless=headless)
            
            if audit_stats.get("active", 0) > 0:
                active_jobs = audit_stats.get("jobs", [])
                if active_jobs:
                    engine.log(f"Active job verified: {active_jobs[0]['title']}")
            else:
                engine.log("PHASE 2: No active jobs. Posting new slot...")
                await engine.run_post_job(headless=headless, company_config=company_config.__dict__)
        
        elif action == Action.LOGIN_ONLY:
            engine.log("Starting authentication process...")
            await engine.run_login(headless=False)  # Always visible for login
        
        elif action == Action.CHECK_COOKIES:
            await engine.run_check_cookies(headless=True)
        
        else:
            engine.log(f"Action {action.value} not implemented for LinkedIn.")
    
    async def _execute_internshala_action(
        self, 
        engine: BaseEngine, 
        action: Action, 
        headless: bool, 
        company_config: CompanyConfig
    ) -> None:
        """Execute Internshala-specific actions."""
        if action == Action.POST_JOB:
            job_config = self._build_job_config(Platform.INTERNSHALA, company_config)
            await engine.run_post_job(job_config=job_config, headless=headless)
        
        elif action in (Action.CLOSE_DEAD_JOBS, Action.DELETE_JOBS):
            await engine.run_close_jobs(headless=headless)
        
        elif action == Action.LOGIN_ONLY:
            await engine.run_login(headless=False)
        
        elif action == Action.CHECK_COOKIES:
            await engine.run_check_cookies(headless=True)
        
        else:
            engine.log(f"Action {action.value} not implemented for Internshala.")
    
    async def _execute_naukri_action(
        self, 
        engine: BaseEngine, 
        action: Action, 
        headless: bool, 
        company_config: CompanyConfig
    ) -> None:
        """Execute Naukri-specific actions."""
        if action == Action.POST_JOB:
            job_config = self._build_job_config(Platform.NAUKRI, company_config)
            await engine.run_post_job(job_config=job_config, headless=headless)
        
        elif action in (Action.CLOSE_DEAD_JOBS, Action.DELETE_JOBS):
            await engine.run_delete_jobs(headless=headless)
        
        elif action == Action.LOGIN_ONLY:
            await engine.run_login(headless=False)
        
        elif action == Action.CHECK_COOKIES:
            await engine.run_check_cookies(headless=True)
        
        else:
            engine.log(f"Action {action.value} not implemented for Naukri.")
    
    async def execute_task(
        self,
        email: str,
        password: str,
        platform: str,
        action: str,
        headless: bool,
        company_config: Dict[str, Any],
        chrome_profile: Optional[str] = None,
        template: Optional[str] = None
    ) -> None:
        """
        Unified executor for cross-platform automation.
        
        Args:
            email: User email for authentication
            password: User password for authentication
            platform: Target platform (linkedin, internshala, naukri)
            action: Action to perform (see Action enum)
            headless: Whether to run browser in headless mode
            company_config: Company configuration dictionary
            chrome_profile: Chrome profile name (LinkedIn only)
            template: Message template (LinkedIn only)
        
        Raises:
            ValueError: If platform or action is invalid
            ImportError: If required engine is not available
        """
        try:
            platform_enum = Platform(platform.lower())
            action_enum = Action(action.lower())
        except ValueError as e:
            raise ValueError(f"Invalid platform or action: {e}")
        
        # Convert company config to typed object
        company = CompanyConfig(
            name=company_config.get("name", ""),
            default_location=company_config.get("default_location", "Delhi"),
            job_titles=company_config.get("job_titles", [])
        )
        
        # Get and initialize engine
        engine_class = self._get_engine_class(platform_enum)
        
        if platform_enum == Platform.LINKEDIN:
            engine = engine_class(
                email, password, template, self.base_dir, 
                chrome_profile=chrome_profile or "Default"
            )
        else:
            engine = engine_class(email, password, company.name, self.base_dir)
        
        # Setup logging
        engine.log = self._create_logger(email, platform_enum)
        
        mode_str = "Headless" if headless else "Visible"
        engine.log(f"Initializing {action_enum.value} ({mode_str})...")
        
        # Execute platform-specific action
        try:
            action_handlers = {
                Platform.LINKEDIN: self._execute_linkedin_action,
                Platform.INTERNSHALA: self._execute_internshala_action,
                Platform.NAUKRI: self._execute_naukri_action
            }
            
            handler = action_handlers[platform_enum]
            await handler(engine, action_enum, headless, company)
            
            engine.log("Cycle completed successfully.")
            
        except asyncio.CancelledError:
            engine.log("STOPPED by user request.")
            raise
        except Exception as e:
            engine.log(f"Error: {str(e)}")
            engine.log(f"Traceback: {traceback.format_exc()}")
            raise
        finally:
            # Clean up active task reference
            self.active_tasks.pop(email, None)
    
    def get_available_platforms(self) -> List[str]:
        """Return list of available platforms."""
        return [p.value for p in self._engines.keys()]
    
    def get_import_errors(self) -> List[str]:
        """Return list of import errors for debugging."""
        return self._import_errors.copy()
