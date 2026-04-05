"""Central logging setup using Loguru."""
import sys
from loguru import logger
from src.config import LOGS_DIR

def setup_logging(log_level: str = "INFO"):
    """Configure global loguru sinks."""
    # Remove default handler
    logger.remove()

    # Console sink
    logger.add(
        sys.stderr,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        enqueue=True,
    )

    # File sink
    log_file = LOGS_DIR / "engine.log"
    logger.add(
        str(log_file),
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="10 MB",
        retention="10 days",
        compression="zip",
        enqueue=True,
    )
    
    logger.debug("Loguru initialized successfully.")
