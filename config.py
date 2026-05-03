import os
from dotenv import load_dotenv

load_dotenv()

SSH_CONFIG = {
    'host': os.getenv('host', 'localhost'),
    'port': int(os.getenv('port', 22)),
    'username': os.getenv('username', ''),
    'password': os.getenv('password', ''),
}
