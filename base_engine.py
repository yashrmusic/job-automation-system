"""
Base Engine Module
Provides the abstract base class for all platform automation engines.
"""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Optional
import asyncio


class BaseAutomationEngine(ABC):
    """
    Abstract base class for job platform automation engines.
    
    All platform-specific engines (LinkedIn, Internshala, Naukri) should inherit
    from this class and implement the required methods.
    """
    
    def __init__(self, email: str, password: str, company_name: str, base_dir: str):
        """
        Initialize the base engine.
        
        Args:
            email: User email for platform authentication
            password: User password for platform authentication
            company_name: Name of the company posting jobs
            base_dir: Base directory for storing data, cookies, etc.
        """
        self.email = email
        self.password = password
        self.company_name = company_name
        self.base_dir = base_dir
        self.log: Callable[[str], None] = print
        self._is_authenticated = False
    
    def _log(self, message: str) -> None:
        """Internal logging method that can be overridden."""
        if hasattr(self, 'log') and callable(self.log):
            self.log(message)
        else:
            print(message)
    
    @abstractmethod
    async def run_login(self, headless: bool = False) -> None:
        """
        Perform login/authentication on the platform.
        
        Args:
            headless: Whether to run browser in headless mode
        """
        pass
    
    @abstractmethod
    async def run_check_cookies(self, headless: bool = True) -> bool:
        """
        Check if valid authentication cookies exist.
        
        Args:
            headless: Whether to run browser in headless mode
            
        Returns:
            True if valid cookies exist, False otherwise
        """
        pass
    
    @abstractmethod
    async def run_post_job(self, headless: bool = True, **kwargs) -> Dict[str, Any]:
        """
        Post a new job on the platform.
        
        Args:
            headless: Whether to run browser in headless mode
            **kwargs: Platform-specific job configuration
            
        Returns:
            Dictionary containing job posting results
        """
        pass
    
    @abstractmethod
    async def run_close_jobs(self, headless: bool = True) -> Dict[str, Any]:
        """
        Close expired or dead jobs on the platform.
        
        Args:
            headless: Whether to run browser in headless mode
            
        Returns:
            Dictionary containing statistics about closed jobs
        """
        pass
    
    @abstractmethod
    async def run_delete_jobs(self, headless: bool = True) -> Dict[str, Any]:
        """
        Delete jobs from the platform.
        
        Args:
            headless: Whether to run browser in headless mode
            
        Returns:
            Dictionary containing statistics about deleted jobs
        """
        pass
    
    @abstractmethod
    async def run_invite_applicants(self, headless: bool = True) -> Dict[str, Any]:
        """
        Invite applicants to apply for jobs (LinkedIn-specific).
        
        Args:
            headless: Whether to run browser in headless mode
            
        Returns:
            Dictionary containing invitation statistics
        """
        pass
    
    async def _ensure_authenticated(self, headless: bool = True) -> bool:
        """
        Ensure the user is authenticated before performing actions.
        
        Args:
            headless: Whether to run browser in headless mode
            
        Returns:
            True if authenticated, False otherwise
        """
        if not self._is_authenticated:
            cookies_valid = await self.run_check_cookies(headless=headless)
            if not cookies_valid:
                self._log("No valid cookies found, performing login...")
                await self.run_login(headless=False)  # Always visible for login
            self._is_authenticated = True
        return self._is_authenticated
    
    def _get_cookie_path(self) -> str:
        """Get the path for storing cookies."""
        import os
        return os.path.join(self.base_dir, "cookies", f"{self.__class__.__name__.lower()}_{self.email}.json")
