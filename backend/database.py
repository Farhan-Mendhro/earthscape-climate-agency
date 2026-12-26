from pymongo import MongoClient
from pymongo.errors import PyMongoError
from config import Config

# Connects only when first used, so Flask starts even if MongoDB is down
client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=2000)

def get_db():
    return client[Config.MONGO_DB]

def is_connected():
    try:
        client.admin.command("ping")
        return True
    except PyMongoError:
        return False
