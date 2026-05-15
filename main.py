import sys
import tkinter as tk
from gui import LinkedInAutomationGUI
from logger import logger_instance as logger

def main():
    """
    Main entry point for the LinkedIn Professional Automation Tool.
    Initializes the root window and handles high-level application lifecycle.
    """
    logger.info("Initializing Application...")
    
    try:
        root = tk.Tk()
        app = LinkedInAutomationGUI(root)
        
        # Handle window closure gracefully
        root.protocol("WM_DELETE_WINDOW", app.on_closing)
        
        logger.info("GUI Started.")
        root.mainloop()
        
    except Exception as e:
        logger.critical(f"Application failed to start: {e}")
        # If GUI didn't start, fallback to console alert
        print(f"CRITICAL ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()