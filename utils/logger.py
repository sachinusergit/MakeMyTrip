import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def _setup(name, filepath, level, mode='a'):
    path = ROOT / filepath
    path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(level)
    fmt = logging.Formatter('%(asctime)s %(levelname)s %(name)s - %(message)s')
    fh = logging.FileHandler(path, mode=mode, encoding='utf-8')
    sh = logging.StreamHandler()
    fh.setFormatter(fmt); sh.setFormatter(fmt)
    logger.addHandler(fh); logger.addHandler(sh)
    logger.propagate = False
    return logger

def get_logger(name='mmt'):
    logger = _setup(name, 'logs/app.log', logging.INFO)
    # ensure file exists even before first log
    (ROOT / 'logs' / 'app.log').touch(exist_ok=True)
    return logger

def get_error_logger(name='mmt.error'):
    logger = _setup(name, 'logs/error/error.log', logging.ERROR)
    (ROOT / 'logs' / 'error' / 'error.log').touch(exist_ok=True)
    return logger
