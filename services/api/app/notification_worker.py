"""Run the email worker as its own process with the API's database settings."""
import argparse
import logging
from time import sleep

from .mail_transport import configured_transport


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true', help='Send one batch and exit')
    args = parser.parse_args()
    transport = configured_transport()
    if transport is None:
        raise SystemExit('Notification email needs a complete, enabled SMTP configuration.')
    from .notifications import run_cycle

    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    logger.info('LocalHands notification worker started')
    while True:
        try:
            run_cycle(transport)
        except Exception as error:
            # Database exception strings can contain statement parameters and account data.
            logger.error('Notification batch failed (%s).', type(error).__name__)
            if args.once:
                raise SystemExit(1) from None
        if args.once:
            return
        sleep(30)


if __name__ == '__main__':
    main()
