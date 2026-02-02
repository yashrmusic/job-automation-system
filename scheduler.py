"""
Scheduler Module for Job Automation System
Handles all scheduled tasks and automation
"""

import asyncio
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
import logging

from models import db, ScheduledJob, AutomationTask, JobPosting, User
from automation_manager import AutomationManager

logger = logging.getLogger(__name__)

class JobScheduler:
    """
    Advanced job scheduler for automation tasks.
    Uses APScheduler for robust scheduling with multiple trigger types.
    """
    
    def __init__(self, automation_manager: AutomationManager):
        self.automation_manager = automation_manager
        self.scheduler = BackgroundScheduler()
        self.active_jobs: Dict[int, str] = {}  # Maps scheduled_job_id to scheduler_job_id
        self.running_tasks: Dict[int, threading.Thread] = {}
        
    def start(self):
        """Start the scheduler"""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("Scheduler started")
            
            # Load and schedule all active jobs from database
            self._load_scheduled_jobs()
    
    def shutdown(self):
        """Shutdown the scheduler"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Scheduler shut down")
    
    def _load_scheduled_jobs(self):
        """Load and schedule all active jobs from database"""
        try:
            with db.app.app_context():
                jobs = ScheduledJob.query.filter_by(status='active').all()
                for job in jobs:
                    self.schedule_job(job)
                logger.info(f"Loaded {len(jobs)} scheduled jobs")
        except Exception as e:
            logger.error(f"Error loading scheduled jobs: {e}")
    
    def schedule_job(self, scheduled_job: ScheduledJob) -> bool:
        """
        Schedule a job in the scheduler
        
        Args:
            scheduled_job: The ScheduledJob model instance
            
        Returns:
            True if scheduled successfully, False otherwise
        """
        try:
            # Remove existing job if present
            if scheduled_job.id in self.active_jobs:
                self.unschedule_job(scheduled_job.id)
            
            # Parse cron expression or use immediate trigger
            if scheduled_job.cron_expression:
                trigger = CronTrigger.from_crontab(scheduled_job.cron_expression)
            else:
                # Run immediately if no cron expression
                trigger = DateTrigger(run_date=datetime.now() + timedelta(seconds=5))
            
            # Create the scheduled task
            scheduler_job = self.scheduler.add_job(
                func=self._execute_scheduled_task,
                trigger=trigger,
                id=f"scheduled_{scheduled_job.id}",
                args=[scheduled_job.id],
                replace_existing=True,
                max_instances=1
            )
            
            self.active_jobs[scheduled_job.id] = scheduler_job.id
            
            # Update next run time
            next_run = scheduler_job.next_run_time
            if next_run:
                scheduled_job.next_run_at = next_run
                db.session.commit()
            
            logger.info(f"Scheduled job {scheduled_job.id}: {scheduled_job.name}")
            return True
            
        except Exception as e:
            logger.error(f"Error scheduling job {scheduled_job.id}: {e}")
            return False
    
    def unschedule_job(self, scheduled_job_id: int) -> bool:
        """
        Remove a job from the scheduler
        
        Args:
            scheduled_job_id: The ID of the scheduled job
            
        Returns:
            True if unscheduled successfully, False otherwise
        """
        try:
            if scheduled_job_id in self.active_jobs:
                scheduler_job_id = self.active_jobs[scheduled_job_id]
                self.scheduler.remove_job(scheduler_job_id)
                del self.active_jobs[scheduled_job_id]
                logger.info(f"Unscheduled job {scheduled_job_id}")
            return True
        except Exception as e:
            logger.error(f"Error unscheduling job {scheduled_job_id}: {e}")
            return False
    
    def pause_job(self, scheduled_job_id: int) -> bool:
        """Pause a scheduled job"""
        try:
            if scheduled_job_id in self.active_jobs:
                scheduler_job_id = self.active_jobs[scheduled_job_id]
                self.scheduler.pause_job(scheduler_job_id)
                logger.info(f"Paused job {scheduled_job_id}")
                return True
        except Exception as e:
            logger.error(f"Error pausing job {scheduled_job_id}: {e}")
            return False
    
    def resume_job(self, scheduled_job_id: int) -> bool:
        """Resume a paused scheduled job"""
        try:
            if scheduled_job_id in self.active_jobs:
                scheduler_job_id = self.active_jobs[scheduled_job_id]
                self.scheduler.resume_job(scheduler_job_id)
                logger.info(f"Resumed job {scheduled_job_id}")
                return True
        except Exception as e:
            logger.error(f"Error resuming job {scheduled_job_id}: {e}")
            return False
    
    def _execute_scheduled_task(self, scheduled_job_id: int):
        """
        Execute a scheduled task
        This runs in a separate thread managed by APScheduler
        """
        def run_task():
            with db.app.app_context():
                try:
                    # Get the scheduled job
                    scheduled_job = ScheduledJob.query.get(scheduled_job_id)
                    if not scheduled_job or scheduled_job.status != 'active':
                        logger.warning(f"Scheduled job {scheduled_job_id} not found or not active")
                        return
                    
                    # Check max runs limit
                    if scheduled_job.max_runs and scheduled_job.run_count >= scheduled_job.max_runs:
                        logger.info(f"Scheduled job {scheduled_job_id} reached max runs")
                        scheduled_job.status = 'completed'
                        self.unschedule_job(scheduled_job_id)
                        db.session.commit()
                        return
                    
                    # Update run count and last run time
                    scheduled_job.run_count += 1
                    scheduled_job.last_run_at = datetime.utcnow()
                    db.session.commit()
                    
                    # Create automation task record
                    task = AutomationTask(
                        task_type=scheduled_job.task_type,
                        platform=scheduled_job.platform,
                        status='running',
                        user_id=scheduled_job.user_id,
                        job_id=scheduled_job.job_posting_id
                    )
                    db.session.add(task)
                    db.session.flush()
                    
                    # Execute the task
                    result = self._perform_automation(scheduled_job, task)
                    
                    # Update task status
                    task.status = 'completed' if result else 'failed'
                    task.completed_at = datetime.utcnow()
                    db.session.commit()
                    
                    # Update next run time
                    scheduler_job = self.scheduler.get_job(f"scheduled_{scheduled_job_id}")
                    if scheduler_job and scheduler_job.next_run_time:
                        scheduled_job.next_run_at = scheduler_job.next_run_time
                        db.session.commit()
                    
                    logger.info(f"Completed scheduled job {scheduled_job_id}")
                    
                except Exception as e:
                    logger.error(f"Error executing scheduled job {scheduled_job_id}: {e}")
                    db.session.rollback()
        
        # Run in a separate thread to avoid blocking the scheduler
        thread = threading.Thread(target=run_task)
        thread.start()
        self.running_tasks[scheduled_job_id] = thread
    
    def _perform_automation(self, scheduled_job: ScheduledJob, task: AutomationTask) -> bool:
        """
        Perform the actual automation task
        
        Args:
            scheduled_job: The scheduled job configuration
            task: The automation task record
            
        Returns:
            True if successful, False otherwise
        """
        try:
            from models import PlatformCredential
            
            # Get user credentials for the platform
            credential = PlatformCredential.query.filter_by(
                user_id=scheduled_job.user_id,
                platform=scheduled_job.platform,
                is_active=True
            ).first()
            
            if not credential:
                logger.error(f"No credentials found for user {scheduled_job.user_id} on {scheduled_job.platform}")
                return False
            
            # Get job posting details if applicable
            company_config = {"name": "", "default_location": "Delhi", "job_titles": []}
            if scheduled_job.job_posting_id:
                job = JobPosting.query.get(scheduled_job.job_posting_id)
                if job and job.company:
                    company_config = {
                        "name": job.company.name,
                        "default_location": job.location or job.company.default_location,
                        "job_titles": [job.title]
                    }
            
            # Set up custom logging to capture task logs
            logs = []
            def task_log(msg):
                logs.append(msg)
                logger.info(f"[Task {task.id}] {msg}")
            
            # Execute the task (async function needs special handling)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                # Run the automation task
                future = asyncio.ensure_future(
                    self.automation_manager.execute_task(
                        email=credential.email,
                        password=credential.password_encrypted,
                        platform=scheduled_job.platform,
                        action=scheduled_job.task_type,
                        headless=True,
                        company_config=company_config,
                        chrome_profile=credential.chrome_profile
                    )
                )
                loop.run_until_complete(future)
                
                # Update task with logs
                import json
                task.logs = json.dumps(logs)
                db.session.commit()
                
                return True
                
            finally:
                loop.close()
                
        except Exception as e:
            logger.error(f"Automation failed for task {task.id}: {e}")
            return False
    
    def get_job_status(self, scheduled_job_id: int) -> Optional[Dict]:
        """
        Get the status of a scheduled job
        
        Args:
            scheduled_job_id: The ID of the scheduled job
            
        Returns:
            Dict with status information or None
        """
        if scheduled_job_id not in self.active_jobs:
            return None
        
        try:
            scheduler_job_id = self.active_jobs[scheduled_job_id]
            job = self.scheduler.get_job(scheduler_job_id)
            
            if job:
                return {
                    'id': scheduled_job_id,
                    'next_run_time': job.next_run_time.isoformat() if job.next_run_time else None,
                    'paused': False  # Simplified for now
                }
        except Exception as e:
            logger.error(f"Error getting job status: {e}")
        
        return None
    
    def get_all_jobs_status(self) -> List[Dict]:
        """Get status of all scheduled jobs"""
        return [self.get_job_status(job_id) for job_id in self.active_jobs.keys()]

# Singleton instance
_scheduler_instance: Optional[JobScheduler] = None

def get_scheduler(automation_manager: Optional[AutomationManager] = None) -> JobScheduler:
    """Get or create the scheduler singleton"""
    global _scheduler_instance
    if _scheduler_instance is None:
        if automation_manager is None:
            raise ValueError("Automation manager required for first initialization")
        _scheduler_instance = JobScheduler(automation_manager)
    return _scheduler_instance
