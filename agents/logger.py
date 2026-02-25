"""
Agents service logger.

Uses the shared logging infrastructure with agents-specific extensions.
"""

from shared import GlobalLoggerBase, LoggerManager, Service

# Configure logging for the agents service
LoggerManager.configure(Service.AGENTS)


class GlobalLogger(GlobalLoggerBase):
    """
    Agents service logger with context support.

    Extends GlobalLoggerBase with agents-specific functionality like flush().
    """

    @classmethod
    def flush(cls, timeout_millis: int = 5000) -> None:
        """
        Flush all buffered log records.

        Parameters
        ----------
        timeout_millis : int, optional
            Maximum time to wait for the OTLP exporter to flush, by default 5000 milliseconds.
        """
        LoggerManager.flush(timeout_millis)
