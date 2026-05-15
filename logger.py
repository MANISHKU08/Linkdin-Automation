import logging
import os
from datetime import datetime

class Logger:
    """
    Centralized logging system for the LinkedIn Automation Tool.
    Handles both file and console output with thread-safe formatting.
    """
    def __init__(self, log_dir="logs"):
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        self.log_file = os.path.join(log_dir, f"linkedin_automation_{datetime.now().strftime('%Y%m%d')}.log")
        
        # Create a custom logger
        self.logger = logging.getLogger("LinkedInAutomation")
        self.logger.setLevel(logging.DEBUG)
        
        # Prevent duplicate handlers if re-initialized
        if not self.logger.handlers:
            # File Handler
            file_handler = logging.FileHandler(self.log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - [%(threadName)s] - %(message)s'
            )
            file_handler.setFormatter(file_formatter)
            
            # Console Handler
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            console_formatter = logging.Formatter(
                '%(asctime)s - %(levelname)s - %(message)s'
            )
            console_handler.setFormatter(console_formatter)
            
            # Add handlers to logger
            self.logger.addHandler(file_handler)
            self.logger.addHandler(console_handler)

    def get_logger(self):
        return self.logger

# Global logger instance
logger_instance = Logger().get_logger()
