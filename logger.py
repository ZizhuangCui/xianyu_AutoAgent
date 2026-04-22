# path: main.py
import base64
import json
import asyncio
import time
import os
import websockets
from loguru import logger
from dotenv import load_dotenv, set_key
from XianyuApis import XianyuApis
import sys
import random
from utils.xianyu_utils import generate_mid, generate_uuid, trans_cookies, generate_device_id, decrypt
from XianyuAgent import XianyuReplyBot
from context_manager import ChatContextManager


def setup_logger() -> None:
    log_level = os.getenv("LOG_LEVEL", "DEBUG").upper()
    log_dir = os.getenv("LOG_DIR", "logs")
    log_file = os.getenv("LOG_FILE", "xianyuautoagent.log")

    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, log_file)

    logger.remove()

    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>"
    )

    logger.add(
        sys.stderr,
        level=log_level,
        format=log_format,
        enqueue=True,
        backtrace=True,
        diagnose=True,
    )

    logger.add(
        log_path,
        level=log_level,
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
        encoding="utf-8",
        enqueue=True,
        backtrace=True,
        diagnose=True,
        rotation="00:00",
        retention="30 days",
        compression="zip",
    )

    logger.info(f"日志级别设置为: {log_level}")
    logger.info(f"日志文件路径: {log_path}")


if __name__ == '__main__':
    if os.path.exists(".env"):
        load_dotenv()
        logger.info("已加载 .env 配置")

    if os.path.exists(".env.example"):
        load_dotenv(".env.example")
        logger.info("已加载 .env.example 默认配置")

    setup_logger()

    check_and_complete_env()

    cookies_str = os.getenv("COOKIES_STR")
    bot = XianyuReplyBot()
    xianyuLive = XianyuLive(cookies_str)
    asyncio.run(xianyuLive.main())