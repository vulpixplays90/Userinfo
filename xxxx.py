from telegram import (
    Update, ReplyKeyboardMarkup, KeyboardButton,
    KeyboardButtonRequestUsers, KeyboardButtonRequestChat, 
    InlineKeyboardMarkup, InlineKeyboardButton
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters, CallbackQueryHandler
)
import logging
import html
from datetime import datetime
from telethon import TelegramClient
from telethon.errors import UsernameInvalidError, UsernameNotOccupiedError, FloodWaitError
import asyncio
import aiohttp, os
from flask import Flask
from threading import Thread
from pymongo import MongoClient

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

bot_info = None
TOKEN = '8439701377:AAHpRiv8oKW9OduGKa3rtdXftNmsdwFYUxU'
API_ID = 23639620
API_HASH = "4f70928dd98150d8da87bf8a7758f6cd"
ADMIN_IDS = [8417932434,8075716305,6897739611]  
Logs_Channel=[-1002583373002]

telethon_client = None

app = Flask('')
@app.route('/')
def home():
    return "I am alive"

def run_http_server():
    app.run(host='0.0.0.0', port=8080) 

def keep_alive():
    t = Thread(target=run_http_server)
    os.system("cls")
    t.start()

# MongoDB setup
client = MongoClient("mongodb+srv://ankushxspycode:ankushxspycode@cluster0.oi291.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")
db = client["User_Info"]

users_collection = db["users"]
searches_collection = db["searches"]
feedbacks_collection = db["feedbacks"]

# --- Database Functions ---
async def add_user_to_db(user_data):
    """Add or update user in database"""
    try:
        users_collection.update_one(
            {"user_id": user_data["user_id"]},
            {"$set": user_data},
            upsert=True
        )
        return True
    except Exception as e:
        logger.error(f"Error adding user to DB: {e}")
        return False

async def add_search_to_db(user_id, search_type, search_query):
    """Add search record to database"""
    try:
        search_data = {
            "user_id": user_id,
            "search_type": search_type,
            "search_query": search_query,
            "timestamp": datetime.now()
        }
        searches_collection.insert_one(search_data)
        return True
    except Exception as e:
        logger.error(f"Error adding search to DB: {e}")
        return False



async def get_total_users():
    """Get total number of users"""
    return users_collection.count_documents({})

async def get_total_searches():
    """Get total number of searches"""
    return searches_collection.count_documents({})

async def get_all_users():
    """Get all users from database"""
    return list(users_collection.find({}))

async def notify_admin(context, message):
    """Notify admin about user activity"""
    for admin_id in Logs_Channel:
        try:
            await context.bot.send_message(
                chat_id=admin_id,
                text=message,
                parse_mode='HTML'
            )
        except Exception as e:
            logger.error(f"Error notifying admin {admin_id}: {e}")

# --- Keyboard Creator ---
def create_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="👤 Share User",
                    request_users=KeyboardButtonRequestUsers(
                        request_id=1, user_is_bot=False, max_quantity=1
                    )
                ),
                KeyboardButton(
                    text="🤖 Share Bot",
                    request_users=KeyboardButtonRequestUsers(
                        request_id=2, user_is_bot=True, max_quantity=1
                    )
                )
            ],
            [
                KeyboardButton(
                    text="👥 Share Group",
                    request_chat=KeyboardButtonRequestChat(
                        request_id=3,
                        chat_is_channel=False,
                        chat_is_created=False,
                        chat_is_forum=None,
                        bot_is_member=True,
                        request_title=True,
                        request_username=True,
                        request_photo=True
                    )
                ),
                KeyboardButton(
                    text="📢 Share Channel",
                    request_chat=KeyboardButtonRequestChat(
                        request_id=4,
                        chat_is_channel=True,
                        chat_is_created=False,
                        bot_is_member=True,
                        request_title=True,
                        request_username=True,
                        request_photo=True
                    )
                )
            ],
            [
                KeyboardButton(text="👤 My Info"),
                KeyboardButton(text="ℹ️ Bot Info"),
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=False,
        input_field_placeholder="Select an option below 👇"
    )

# --- Initialize Telethon ---
async def init_telethon():
    global telethon_client
    try:
        telethon_client = TelegramClient('user_info_bot_session', API_ID, API_HASH)
        await telethon_client.start(bot_token=TOKEN)
        logger.info("Telethon client started successfully")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize Telethon client: {e}")
        return False

# --- Get user info via Telethon ---
async def get_user_info_via_telethon(user_identifier):
    """Get user information using Telethon"""
    if not telethon_client:
        success = await init_telethon()
        if not success:
            return None, "Telethon client not initialized"
    
    try:
        if isinstance(user_identifier, str):
            if user_identifier.startswith('@'):
                user_identifier = user_identifier[1:]
            
            if user_identifier.isdigit():
                user = await telethon_client.get_entity(int(user_identifier))
            else:
                user = await telethon_client.get_entity(user_identifier)
        else:
            user = await telethon_client.get_entity(user_identifier)
        
        return user, None
    except (UsernameInvalidError, UsernameNotOccupiedError):
        return None, "Invalid username or user not found"
    except ValueError:
        return None, "Invalid user identifier"
    except FloodWaitError as e:
        return None, f"Flood wait error: Please wait {e.seconds} seconds"
    except Exception as e:
        return None, f"Error fetching user info: {str(e)}"

# --- Format Telethon user info ---
def format_telethon_user_info(user, include_adv_button=True):
    """Format user information from Telethon into a readable message"""
    if not user:
        return "No user information available"
    
    info_text = f"👤 <b>User {html.escape(user.first_name) if user.first_name else 'N/A'}</b>\n\n"

    info_text += (
        f"🆔 <b>ID:</b> <code>{user.id}</code>\n"
        f"📛 <b>First Name:</b> {html.escape(user.first_name) if user.first_name else 'N/A'}\n"
        f"📛 <b>Last Name:</b> {html.escape(user.last_name) if user.last_name else 'N/A'}\n"
        f"🔗 <b>Username:</b> @{user.username if user.username else 'N/A'}\n"
    )
    
    if user.username:
        info_text += f"🔗 <b>Profile Link:</b> <a href='https://t.me/{user.username}'>Click Here</a>\n"
    
    if hasattr(user, 'premium') and user.premium:
        info_text += f"💎 <b>Is Premium:</b> Yes\n"
    
    if hasattr(user, 'verified') and user.verified:
        info_text += f"✅ <b>Verified:</b> Yes\n"
    
    if hasattr(user, 'restricted') and user.restricted:
        info_text += f"🚫 <b>Restricted:</b> Yes\n"
    
    if hasattr(user, 'scam') and user.scam:
        info_text += f"⚠️ <b>Scam:</b> Yes\n"
    
    if hasattr(user, 'fake') and user.fake:
        info_text += f"🎭 <b>Fake:</b> Yes\n"
    
    if hasattr(user, 'phone') and user.phone:
        info_text += f"📞 <b>Phone:</b> {user.phone}\n"
    
    info_text += f"\n🕒 <b>Info fetched at:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    
    reply_markup = None
    if include_adv_button:
        keyboard = [
            [InlineKeyboardButton("📊 Get Advanced Info", callback_data=f"adv_info_{user.id}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
    
    return info_text, reply_markup

# --- Get advanced user info from API ---
async def get_advanced_user_info(user_id):
    """Fetch advanced user information from the API"""
    url = f"https://tg-info-neon.vercel.app/user-details?user={user_id}"
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    return {"success": False, "error": f"API returned status code {response.status}"}
    except asyncio.TimeoutError:
        return {"success": False, "error": "Request timed out"}
    except Exception as e:
        return {"success": False, "error": str(e)}

# --- Format advanced user info ---
def format_advanced_user_info(api_data, user_id):
    """Format the advanced user information from the API response"""
    if not api_data.get("success"):
        error = api_data.get("error", "Unknown error")
        return f"❌ Failed to fetch advanced information:\n{html.escape(error)}"
    
    data = api_data.get("data", {})
    
    first_msg_date = data.get("first_msg_date", "N/A")
    if first_msg_date != "N/A":
        try:
            first_msg_date = datetime.strptime(first_msg_date, "%Y-%m-%dT%H:%M:%SZ").strftime("%Y-%m-%d %H:%M:%S")
        except:
            pass
    
    last_msg_date = data.get("last_msg_date", "N/A")
    if last_msg_date != "N/A":
        try:
            last_msg_date = datetime.strptime(last_msg_date, "%Y-%m-%dT%H:%M:%SZ").strftime("%Y-%m-%d %H:%M:%S")
        except:
            pass
    
    first_name = data.get('first_name', 'N/A')
    last_name = data.get('last_name', 'N/A')
    
    info_text = (
        f"📊 <b>Advanced User Information</b>\n\n"
        f"🆔 <b>User ID:</b> <code>{user_id}</code>\n"
        f"👤 <b>Old/New First Name:</b> {html.escape(str(first_name)) if first_name else 'N/A'}\n"
        f"👤 <b>Old/New Last Name:</b> {html.escape(str(last_name)) if last_name else 'N/A'}\n"
        f"🤖 <b>Is Bot:</b> {'Yes' if data.get('is_bot') else 'No'}\n"
        f"🟢 <b>Is Active:</b> {'Yes' if data.get('is_active') else 'No'}\n"
        f"📅 <b>First Message Date:</b> {first_msg_date}\n"
        f"📅 <b>Last Message Date:</b> {last_msg_date}\n"
        f"💬 <b>Total Messages:</b> {data.get('total_msg_count', 'N/A')}\n"
        f"👥 <b>Groups In:</b> {data.get('total_groups', 'N/A')}\n"
        f"💬 <b>Group Messages:</b> {data.get('msg_in_groups_count', 'N/A')}\n"
        f"👑 <b>Admin In Groups:</b> {data.get('adm_in_groups', 'N/A')}\n"
        f"📛 <b>Name Changes:</b> {data.get('names_count', 'N/A')}\n"
        f"🔗 <b>Username Changes:</b> {data.get('usernames_count', 'N/A')}\n\n"
        f"🕒 <b>Info fetched at:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"⛔️<b>This Info Based On users Old Data</b>\n by @AnkuCode"
    )
    
    return info_text

# --- Callback Query Handler ---
async def callback_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data.startswith("adv_info_"):
        user_id = query.data.split("_")[2]
        
        message = await query.message.reply_text(
            text="⏳ Fetching advanced information...",
            parse_mode='HTML'
        )
        
        api_data = await get_advanced_user_info(user_id)
        advanced_info = format_advanced_user_info(api_data, user_id)
        
        try:
            await message.delete()
        except:
            pass
        
        await query.message.reply_text(
            text=advanced_info,
            parse_mode='HTML'
        )
        
        # Log the search
        await add_search_to_db(query.from_user.id, "advanced_info", user_id)

# --- Start Command ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    user_data = {
        "user_id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "username": user.username,
        "language_code": user.language_code,
        "is_premium": getattr(user, 'is_premium', False),
        "joined_date": datetime.now(),
        "last_active": datetime.now()
    }
    
    await add_user_to_db(user_data)
    
    # Notify admin
    admin_message = (
        f"🆕 <b>New User Started Bot</b>\n\n"
        f"👤 <b>User:</b> {html.escape(user.first_name) if user.first_name else 'N/A'}\n"
        f"🆔 <b>ID:</b> <code>{user.id}</code>\n"
        f"🔗 <b>Username:</b> @{user.username if user.username else 'N/A'}\n"
        f"📅 <b>Joined:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    await notify_admin(context, admin_message)

    welcome_text = (
        f"👋 <b>Heyy {html.escape(user.first_name)}</b>\n"
        f"🆔<b>ID:</b> <code>{user.id}</code>\n\n"
        "🤖 This bot can provide the user ID of any user, bot, group, or channel.\n"
        "👉 Just share it with me using the buttons below.\n\n"
        "📌 You can also get info using:\n"
        "<code>/info &lt;user_id&gt;</code> or <code>/info &lt;username&gt;</code>\n\n"
        "ℹ️ Use /help to know about bot \nUse: /feedback to send feedback to the admin.\n\n"
        "🔐 <b>Privacy Note:</b> I only process data explicitly shared with me."
    )


    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔧 Developer", url="https://t.me/AnkuCode"),
        InlineKeyboardButton("📢 Channel", url="https://t.me/Ankudev")]  
    ])

    await update.message.reply_text(
        welcome_text,
        reply_markup=keyboard,
        parse_mode='HTML'
    )

    await update.message.reply_text(
        "‼️Choose an option:",
        reply_markup=create_main_keyboard()
    )

# --- Refresh command ---
async def refresh(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔄 Keyboard refreshed!",
        reply_markup=create_main_keyboard()
    )

# --- Stats Command ---
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ This command is only for admins.")
        return
    
    total_users = await get_total_users()
    total_searches = await get_total_searches()
    
    stats_text = (
        f"📊 <b>Bot Statistics</b>\n\n"
        f"👥 <b>Total Users:</b> {total_users}\n"
        f"🔍 <b>Total Searches:</b> {total_searches}\n"
        f"🕒 <b>Last Updated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    await update.message.reply_text(
        stats_text,
        parse_mode='HTML'
    )

# --- Feedback Command ---
async def feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "❌ Please provide feedback text.\n\n"
            "Example: <code>/feedback This bot is amazing!</code>",
            parse_mode='HTML'
        )
        return
    
    feedback_text = ' '.join(context.args)
    user = update.effective_user
    

    
    # Notify admin
    admin_message = (
        f"📝 <b>New Feedback Received</b>\n\n"
        f"👤 <b>From:</b> {html.escape(user.first_name) if user.first_name else 'N/A'}\n"
        f"🆔 <b>ID:</b> <code>{user.id}</code>\n"
        f"🔗 <b>Username:</b> @{user.username if user.username else 'N/A'}\n"
        f"💬 <b>Feedback:</b> {html.escape(feedback_text)}\n\n"
        f"📅 <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    await notify_admin(context, admin_message)
    
    await update.message.reply_text(
        "✅ Thank you for your feedback! It has been sent to the admin.",
        reply_markup=create_main_keyboard()
    )

# --- Broadcast Command ---
async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ This command is only for admins.")
        return
    
    if not context.args:
        await update.message.reply_text(
            "❌ Please provide a message to broadcast.\n\n"
            "Example: <code>/broadcast Hello everyone!</code>",
            parse_mode='HTML'
        )
        return
    
    broadcast_text = ' '.join(context.args)
    users = await get_all_users()
    total_users = len(users)
    successful = 0
    failed = 0
    
    # Send initial status
    status_message = await update.message.reply_text(
        f"📢 <b>Starting Broadcast</b>\n\n"
        f"👥 <b>Total Users:</b> {total_users}\n"
        f"✅ <b>Successful:</b> 0\n"
        f"❌ <b>Failed:</b> 0\n"
        f"📊 <b>Progress:</b> 0%",
        parse_mode='HTML'
    )
    
    # Prepare final broadcast message with "From Admin"
    final_broadcast = (
        f"<b>From Admin:</b>\n\n"
        f"{broadcast_text}"
    )
    
    # Send broadcast to all users
    for i, user in enumerate(users):
        try:
            await context.bot.send_message(
                chat_id=user["user_id"],
                text=final_broadcast,
                parse_mode='HTML'
            )
            successful += 1
        except Exception as e:
            failed += 1
            logger.error(f"Error sending broadcast to user {user['user_id']}: {e}")
        
        if (i + 1) % 10 == 0 or (i + 1) == total_users:
            progress = int((i + 1) / total_users * 100)
            try:
                await status_message.edit_text(
                    f"📢 <b>Broadcast in Progress</b>\n\n"
                    f"👥 <b>Total Users:</b> {total_users}\n"
                    f"✅ <b>Successful:</b> {successful}\n"
                    f"❌ <b>Failed:</b> {failed}\n"
                    f"📊 <b>Progress:</b> {progress}%",
                    parse_mode='HTML'
                )
            except:
                pass
    
    # Send final result
    result_text = (
        f"📢 <b>Broadcast Completed</b>\n\n"
        f"👥 <b>Total Users:</b> {total_users}\n"
        f"✅ <b>Successful:</b> {successful}\n"
        f"❌ <b>Failed:</b> {failed}\n"
        f"📈 <b>Success Rate:</b> {int(successful/total_users*100) if total_users > 0 else 0}%"
    )
    
    await status_message.edit_text(
        result_text,
        parse_mode='HTML'
    )

# --- Search User Handler ---
async def search_user_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "<b>Please provide a username or user ID to search for</b>\n\n"
            "Example:\n"
            "<code>/info username</code> or <code>/info 123456789</code>",
            parse_mode='HTML'
        )
        return

    user_identifier = context.args[0]
    
    # Log the search
    await add_search_to_db(update.effective_user.id, "user_search", user_identifier)

    x = await update.message.reply_text(
        f"🔍 Searching for <b>{html.escape(user_identifier)}</b>...\n\n"
        "⚠️ Sometimes fetching user info using user ID is difficult.\n"
        "👉 Please provide a username if possible for a smoother response.",
        parse_mode='HTML'
    )

    user, error = await get_user_info_via_telethon(user_identifier)
    await x.delete()

    if error:
        await update.message.reply_text(
            f"❌ <b>Error:</b> {html.escape(error)}\n\n"
            "⚠️ Fetching info by user ID can fail sometimes due to privacy restrictions or limitations.\n"
            "👉 Please try using a <b>username</b> instead, if available.",
            parse_mode='HTML',
            reply_markup=create_main_keyboard()
        )
        return

    info_text, reply_markup = format_telethon_user_info(user)
    await update.message.reply_text(
        info_text,
        parse_mode='HTML',
        reply_markup=reply_markup
    )

# --- Users Shared Handler ---
async def users_shared_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if update.message.users_shared:
            request_id = update.message.users_shared.request_id
            user_id = update.message.users_shared.users[0].user_id
            
            # Log the search
            await add_search_to_db(update.effective_user.id, "user_shared", user_id)
            
            user, error = await get_user_info_via_telethon(user_id)
            
            if error:
                await update.message.reply_text(
                    f"✅ <b>Here is your request</b>\n"
                    f"👤 <b>User ID:</b> <code>{user_id}</code>\n\n"
                    f"<b>📌check info related to this ID via</b>:\n"
                    f"<code>/info {user_id}</code> (if available)\n\n"
                    f"— by @AnkuCode",
                    parse_mode='HTML',
                    reply_markup=create_main_keyboard()
                )
            else:
                info_text, reply_markup = format_telethon_user_info(user)
                await update.message.reply_text(
                    info_text,
                    parse_mode='HTML',
                    reply_markup=reply_markup
                )
                
        elif update.message.user_shared:
            request_id = update.message.user_shared.request_id
            user_id = update.message.user_shared.user_id
            
            # Log the search
            await add_search_to_db(update.effective_user.id, "user_shared", user_id)
            
            user, error = await get_user_info_via_telethon(user_id)
            
            if error:
                await update.message.reply_text(
                    f"✅ <b>Here is your request</b>\n"
                    f"👤 <b>User ID:</b> <code>{user_id}</code>\n\n"
                    f"<b>📌check info related to this ID via</b>:\n"
                    f"<code>/info {user_id}</code> (if available)\n\n"
                    f"— by @AnkuCode",
                    parse_mode='HTML',
                    reply_markup=create_main_keyboard()
                )
            else:
                info_text, reply_markup = format_telethon_user_info(user)
                await update.message.reply_text(
                    info_text,
                    parse_mode='HTML',
                    reply_markup=reply_markup
                )
        else:
            await update.message.reply_text(
                "❌ No user information was found in the shared data. Please try again.",
                reply_markup=create_main_keyboard()
            )
    except Exception as e:
        logger.error(f"Error in users_shared_handler: {e}")
        await update.message.reply_text(
            "❌ Failed to process the shared user. Please try again.",
            reply_markup=create_main_keyboard()
        )

# --- Chat Shared Handler ---
async def chat_shared_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if update.message.chat_shared:
            request_id = update.message.chat_shared.request_id
            chat_id = update.message.chat_shared.chat_id
            
            # Log the search
            await add_search_to_db(update.effective_user.id, "chat_shared", chat_id)
            
            if request_id == 3:  # Group
                await update.message.reply_text(
                    f"✅ <b>Here is your request</b>\n"
                    f"👥 <b>Group ID:</b> <code>{chat_id}</code>\n\n"
                    f"— by @AnkuCode",
                    parse_mode='HTML',
                    reply_markup=create_main_keyboard()
                )
            elif request_id == 4:  # Channel
                await update.message.reply_text(
                    f"✅ <b>Here is your request</b>\n"
                    f"📍 <b>Channel Id ID:</b> <code>{chat_id}</code>\n\n"
                    f"— by @AnkuCode",
                    parse_mode='HTML',
                    reply_markup=create_main_keyboard()
                )
    except Exception as e:
        logger.error(f"Error in chat_shared_handler: {e}")
        await update.message.reply_text(
            "❌ Failed to process the shared chat. Please try again.",
            reply_markup=create_main_keyboard()
        )

# --- Me Button ---
async def me_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    info_text, reply_markup = format_telethon_user_info(user)
    await update.message.reply_text(
        info_text,
        parse_mode='HTML',
        reply_markup=reply_markup
    )

# --- Bot Info Handler ---
async def bot_info_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        global bot_info
        if not bot_info:
            bot_info = await context.bot.get_me()
            
        created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        info_text = (
            f"🤖 <b>Bot Information</b>\n\n"
            f"🆔 <b>ID:</b> <code>{bot_info.id}</code>\n"
            f"📛 <b>Name:</b> {bot_info.first_name}\n"
            f"🔗 <b>Username:</b> @{bot_info.username}\n"
            f"📝 <b>Can Join Groups:</b> {bot_info.can_join_groups}\n"
            f"📚 <b>Can Read Messages:</b> {bot_info.can_read_all_group_messages}\n"
            f"🔄 <b>Supports Inline:</b> {bot_info.supports_inline_queries}\n\n"
            f"🕒 <b>Info generated:</b> {created}"
        )
        
        await update.message.reply_text(
            info_text,
            parse_mode='HTML',
            reply_markup=create_main_keyboard()
        )
    except Exception as e:
        logger.error(f"Error in bot_info_handler: {e}")
        await update.message.reply_text(
            "❌ Failed to retrieve bot information.",
            reply_markup=create_main_keyboard()
        )

# --- Error Handler ---
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(msg="Exception while handling an update:", exc_info=context.error)
    
    try:
        if update and hasattr(update, 'message'):
            await update.message.reply_text(
                "⚠️ An error occurred while processing your request. Please try again.",
                reply_markup=create_main_keyboard()
            )
    except Exception as e:
        logger.error(f"Error in error handler: {e}")

# --- Unknown Message Handler ---
async def unknown_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤔 I don't understand that command. Please use the buttons below to interact with me.",
        reply_markup=create_main_keyboard()
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "🤖 <b>User Info Bot Help</b>\n\n"
        "This bot provides Telegram user IDs and user info.\n"
        "👉 Just share a user via the button or commands below.\n\n"
        "<b>Commands:</b>\n"
        "/stats - For admins only: Get bot usage statistics.\n"
        "/info &lt;username/user_id&gt; - Search info about a Telegram user.\n"
        "/feedback - Send feedback directly to the admin.\n\n"
        "📌 To get started, share a user with the bot using the button below."
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔧 Developer", url="https://t.me/AnkuCode"),
            InlineKeyboardButton("📢 Channel", url="https://t.me/Ankudev")
        ]
    ])

    await update.message.reply_text(help_text, parse_mode='HTML', reply_markup=keyboard)

# --- Main ---
def main():
    application = ApplicationBuilder().token(TOKEN).build()

    # Initialize Telethon
    asyncio.get_event_loop().run_until_complete(init_telethon())

    # Handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("info", search_user_handler))
    application.add_handler(CommandHandler("refresh", refresh))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("feedback", feedback))
    application.add_handler(CommandHandler("broad", broadcast))
    application.add_handler(CallbackQueryHandler(callback_query_handler))
    application.add_handler(MessageHandler(filters.StatusUpdate.USERS_SHARED, users_shared_handler))
    application.add_handler(MessageHandler(filters.StatusUpdate.CHAT_SHARED, chat_shared_handler))
    application.add_handler(MessageHandler(filters.TEXT & filters.Regex("^👤 My Info$"), me_handler))
    application.add_handler(MessageHandler(filters.TEXT & filters.Regex("^ℹ️ Bot Info$"), bot_info_handler))
    application.add_handler(MessageHandler(filters.TEXT & filters.Regex("^🔄 Refresh$"), refresh))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown_message))
    application.add_error_handler(error_handler)

    logger.info("Bot is starting...")
    application.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    keep_alive()
    main()