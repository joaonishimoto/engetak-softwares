"""
Logging Configuration for EngetakXBP

Provides centralized structured logging across all modules with:
- Console output for user-facing messages
- File logging for debugging and diagnostics
- Separate log levels per module
- Rotation and retention policies

Usage:
    from shared.logging_config import get_logger
    
    logger = get_logger(__name__)
    logger.info("Application started")
    logger.error("An error occurred")
"""

import logging
import logging.handlers
import os
import sys
from pathlib import Path
from typing import Optional


# Default configuration
_DEFAULT_LOG_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Engetak" / "EngetakXBP" / "logs"
_DEFAULT_LOG_FILE = _DEFAULT_LOG_DIR / "engetak_xbp.log"
_DEFAULT_LOG_LEVEL = logging.INFO
_DEFAULT_FILE_LEVEL = logging.DEBUG


def setup_logging(
    log_dir: Optional[Path] = None,
    log_file: Optional[Path] = None,
    console_level: int = logging.INFO,
    file_level: int = logging.DEBUG,
    max_bytes: int = 5 * 1024 * 1024,  # 5 MB
    backup_count: int = 5,
) -> None:
    """
    Configure centralized logging for the application.
    
    Args:
        log_dir: Directory to store log files. Defaults to %LOCALAPPDATA%/Engetak/EngetakXBP/logs
        log_file: Path to log file. Defaults to <log_dir>/engetak_xbp.log
        console_level: Log level for console output (default: INFO)
        file_level: Log level for file output (default: DEBUG)
        max_bytes: Maximum size of log file before rotation (default: 5 MB)
        backup_count: Number of backup log files to keep (default: 5)
    
    Returns:
        None
    
    Raises:
        IOError: If log directory cannot be created
    """
    # Set defaults
    if log_dir is None:
        log_dir = _DEFAULT_LOG_DIR
    if log_file is None:
        log_file = _DEFAULT_LOG_FILE
    
    # Ensure log directory exists
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"[WARNING] Não foi possível criar diretório de logs: {e}", file=sys.stderr)
        return
    
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(file_level)  # Set to lowest level; handlers will filter
    
    # Remove existing handlers (prevent duplicates if called multiple times)
    root_logger.handlers.clear()
    
    # Create formatter
    log_format = "%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"
    formatter = logging.Formatter(log_format, datefmt=date_format)
    
    # Console handler: so quando existe console (no .exe sem console, sys.stdout e None)
    if sys.stdout is not None:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(console_level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)
    
    # File handler (with rotation)
    try:
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(file_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    except OSError as e:
        print(f"[WARNING] Não foi possível configurar logging em arquivo: {e}", file=sys.stderr)
    
    # Suppress verbose third-party loggers
    logging.getLogger("win32com").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)


def get_logger(name: str, level: Optional[int] = None) -> logging.Logger:
    """
    Get a logger for a specific module.
    
    Args:
        name: Logger name, typically __name__
        level: Optional log level override for this logger
    
    Returns:
        logging.Logger instance configured for the module
    """
    logger = logging.getLogger(name)
    if level is not None:
        logger.setLevel(level)
    return logger


def get_log_file_path() -> Path:
    """
    Get the path to the current log file.
    
    Returns:
        Path to log file
    """
    return _DEFAULT_LOG_FILE


def enable_debug_logging() -> None:
    """
    Enable DEBUG level logging on all handlers (for troubleshooting).
    
    Useful for diagnostic commands or when the user requests verbose output.
    """
    root_logger = logging.getLogger()
    for handler in root_logger.handlers:
        handler.setLevel(logging.DEBUG)


# Module-level configuration
_INITIALIZED = False


def _init_logging_once() -> None:
    """
    Initialize logging on module import (called once).
    
    This ensures logging is ready before any other modules use it.
    """
    global _INITIALIZED
    if not _INITIALIZED:
        setup_logging()
        _INITIALIZED = True


# Auto-initialize on import
_init_logging_once()
