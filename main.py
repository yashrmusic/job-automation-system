"""
Job Automation System - Main Application
CLI interface for managing job automation across multiple platforms.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

from automation_manager import AutomationManager, Action, Platform
from config_manager import ConfigManager, CompanySettings, AppConfig, DEFAULT_JOB_TEMPLATES
from utils import setup_logging, TaskTimer, validate_email


class JobAutomationCLI:
    """Command-line interface for job automation system."""
    
    def __init__(self):
        self.base_dir = Path.cwd()
        self.config_manager = ConfigManager(self.base_dir)
        self.job_logs: Dict[str, List[str]] = {}
        self.active_tasks: Dict[str, any] = {}
        self.automation_manager = AutomationManager(
            self.job_logs, 
            self.active_tasks, 
            str(self.base_dir)
        )
        self.logger = setup_logging()
    
    def init_config(self) -> None:
        """Initialize default configuration files."""
        print("Initializing configuration files...")
        
        # Create default app config
        app_config = AppConfig()
        self.config_manager.save_app_config(app_config)
        
        # Create sample company
        sample_company = CompanySettings(
            name="Sample Company",
            default_location="Mumbai",
            job_titles=["Software Engineer", "Product Manager"],
            description_template="Join our innovative team!",
            contact_email="hr@samplecompany.com"
        )
        self.config_manager.save_companies({"sample_company": sample_company})
        
        # Create default templates
        self.config_manager.save_templates(DEFAULT_JOB_TEMPLATES)
        
        print("✓ Configuration initialized successfully!")
        print(f"  Config directory: {self.config_manager.config_dir}")
        print(f"  Data directory: {self.config_manager.data_dir}")
        print(f"  Cookies directory: {self.config_manager.cookies_dir}")
        print(f"  Logs directory: {self.config_manager.logs_dir}")
    
    def list_platforms(self) -> None:
        """List available platforms."""
        platforms = self.automation_manager.get_available_platforms()
        
        if platforms:
            print("\nAvailable platforms:")
            for platform in platforms:
                print(f"  ✓ {platform}")
        else:
            print("\nNo platforms available. Engine modules not found.")
        
        errors = self.automation_manager.get_import_errors()
        if errors:
            print("\nImport errors:")
            for error in errors:
                print(f"  ✗ {error}")
    
    def list_actions(self) -> None:
        """List available actions."""
        print("\nAvailable actions:")
        for action in Action:
            print(f"  • {action.value}")
    
    async def run_task(
        self,
        email: str,
        password: str,
        platform: str,
        action: str,
        headless: bool,
        company_name: Optional[str] = None,
        chrome_profile: Optional[str] = None,
        template: Optional[str] = None
    ) -> None:
        """Run a single automation task."""
        if not validate_email(email):
            print(f"Error: Invalid email format: {email}")
            return
        
        # Load company config
        companies = self.config_manager.load_companies()
        company_config = companies.get(company_name, CompanySettings(name=company_name or "Unknown"))
        
        print(f"\n{'='*60}")
        print(f"Running task:")
        print(f"  Platform: {platform}")
        print(f"  Action: {action}")
        print(f"  User: {email}")
        print(f"  Company: {company_config.name}")
        print(f"  Headless: {headless}")
        print(f"{'='*60}\n")
        
        try:
            with TaskTimer(f"{platform}_{action}", self.logger):
                await self.automation_manager.execute_task(
                    email=email,
                    password=password,
                    platform=platform,
                    action=action,
                    headless=headless,
                    company_config=company_config.to_dict(),
                    chrome_profile=chrome_profile,
                    template=template
                )
            
            # Print logs
            logs = self.job_logs.get(email, [])
            if logs:
                print("\nExecution logs:")
                for log in logs:
                    print(f"  {log}")
            
            print(f"\n✓ Task completed successfully!")
            
        except Exception as e:
            print(f"\n✗ Task failed: {e}")
            sys.exit(1)
    
    def show_logs(self, email: Optional[str] = None) -> None:
        """Show job logs for a user."""
        if email:
            logs = self.job_logs.get(email, [])
            if logs:
                print(f"\nLogs for {email}:")
                for log in logs:
                    print(f"  {log}")
            else:
                print(f"\nNo logs found for {email}")
        else:
            print("\nAll logs:")
            for user, logs in self.job_logs.items():
                print(f"\n{user}:")
                for log in logs:
                    print(f"  {log}")
    
    def interactive_mode(self) -> None:
        """Run in interactive mode."""
        print("\n" + "="*60)
        print("Job Automation System - Interactive Mode")
        print("="*60 + "\n")
        
        # Show available platforms
        self.list_platforms()
        
        # Get user input
        platform = input("\nSelect platform: ").strip().lower()
        
        self.list_actions()
        action = input("\nSelect action: ").strip().lower()
        
        email = input("\nEnter email: ").strip()
        password = input("Enter password: ").strip()
        
        headless_input = input("Run headless? (y/n, default: y): ").strip().lower()
        headless = headless_input != 'n'
        
        company = input("Company name (optional): ").strip() or None
        
        # Run task
        asyncio.run(self.run_task(
            email=email,
            password=password,
            platform=platform,
            action=action,
            headless=headless,
            company_name=company
        ))


def create_parser() -> argparse.ArgumentParser:
    """Create command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Job Automation System - Automate job posting across multiple platforms",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Initialize configuration
  python main.py init
  
  # List available platforms
  python main.py platforms
  
  # Run a task
  python main.py run -e user@example.com -p password123 --platform linkedin --action post_job
  
  # Run with company
  python main.py run -e user@example.com -p password123 --platform naukri --action post_job --company "My Company"
  
  # Interactive mode
  python main.py interactive
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Init command
    subparsers.add_parser('init', help='Initialize configuration files')
    
    # Platforms command
    subparsers.add_parser('platforms', help='List available platforms')
    
    # Actions command
    subparsers.add_parser('actions', help='List available actions')
    
    # Run command
    run_parser = subparsers.add_parser('run', help='Run an automation task')
    run_parser.add_argument('-e', '--email', required=True, help='User email')
    run_parser.add_argument('-p', '--password', required=True, help='User password')
    run_parser.add_argument('--platform', required=True, choices=['linkedin', 'internshala', 'naukri'],
                           help='Target platform')
    run_parser.add_argument('--action', required=True,
                           choices=[a.value for a in Action],
                           help='Action to perform')
    run_parser.add_argument('--company', help='Company name')
    run_parser.add_argument('--visible', action='store_true',
                           help='Run in visible mode (not headless)')
    run_parser.add_argument('--chrome-profile', help='Chrome profile name (LinkedIn only)')
    run_parser.add_argument('--template', help='Message template file path')
    
    # Logs command
    logs_parser = subparsers.add_parser('logs', help='Show execution logs')
    logs_parser.add_argument('--email', help='Filter by email')
    
    # Interactive command
    subparsers.add_parser('interactive', help='Run in interactive mode')
    
    return parser


async def main():
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    cli = JobAutomationCLI()
    
    if args.command == 'init':
        cli.init_config()
    
    elif args.command == 'platforms':
        cli.list_platforms()
    
    elif args.command == 'actions':
        cli.list_actions()
    
    elif args.command == 'run':
        template_content = None
        if args.template:
            try:
                with open(args.template, 'r') as f:
                    template_content = f.read()
            except FileNotFoundError:
                print(f"Warning: Template file not found: {args.template}")
        
        await cli.run_task(
            email=args.email,
            password=args.password,
            platform=args.platform,
            action=args.action,
            headless=not args.visible,
            company_name=args.company,
            chrome_profile=args.chrome_profile,
            template=template_content
        )
    
    elif args.command == 'logs':
        cli.show_logs(args.email)
    
    elif args.command == 'interactive':
        cli.interactive_mode()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
        sys.exit(0)
