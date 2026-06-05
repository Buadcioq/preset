# Sheber Telegram Bot v3.2 -- улучшенная обработка без ореолов и смазывания
import io, os, asyncio
from PIL import Image, ImageFilter, ImageEnhance
from rembg import remove, new_session
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from telegram.request import HTTPXRequest

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
WHATSAPP_PHONE = os.getenv("WHATSAPP_PHONE", "77000000000")

OUTPUT_SIZE = 1080
PADDING = 140
LOGO_PATH = "logo_sheber.png"

PRESETS = {
    "dark": {"name":"Dark Moody","top":(18,18,20),"bottom":(45,45,50),"logo_opacity":0.9},
    "light":{"name":"Minimal White","top":(250,250,250),"bottom":(235,235,235),"logo_opacity":0.8},
    "beige":{"name":"Beige Aesthetic","top":(245,241,232),"bottom":(230,220,205),"logo_opacity":0.85}
}

user_preset = {}
user_price = {}
album_buffer = {}

REMBG_SESSION = new_session("isnet-general-use")

def create_gradient_bg(size, top, bottom):
    bg = Image.new("RGB",(size,size),top)
    for y in range(size):
        a=y/size
        r=int(top[0]*(1-a)+bottom[0]*a)
        g=int(top[1]*(1-a)+bottom[1]*a)
        b=int(top[2]*(1-a)+bottom[2]*a)
        for x in range(size):
            bg.putpixel((x,y),(r,g,b))
    return bg.filter(ImageFilter.GaussianBlur(1.5))

def load_logo(opacity=0.9):
    if not os.path.exists(LOGO_PATH): return None
    logo=Image.open(LOGO_PATH).convert("RGBA")
    logo.thumbnail((200,200), Image.LANCZOS)
    alpha=logo.split()[3].point(lambda p:int(p*opacity))
    logo.putalpha(alpha)
    return logo

def clean_cutout(img_bytes):
    img = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
    cutout = remove(
        img,
        session=REMBG_SESSION,
        alpha_matting=True,
        alpha_matting_foreground_threshold=240,
        alpha_matting_background_threshold=10,
        alpha_matting_erode_size=6
    )
    r,g,b,a = cutout.split()
    a = a.filter(ImageFilter.GaussianBlur(0.7))
    a = ImageEnhance.Contrast(a).enhance(1.4)
    cutout = Image.merge("RGBA", (r,g,b,a))
    bbox = cutout.getbbox()
    if bbox:
        cutout = cutout.crop((bbox[0]-2, bbox[1]-2, bbox[2]+2, bbox[3]+2))
    cutout = ImageEnhance.Sharpness(cutout).enhance(1.2)
    return cutout

def process_image(img_bytes, preset_key):
    preset=PRESETS[preset_key]
    cutout = clean_cutout(img_bytes)
    max_side=OUTPUT_SIZE-PADDING*2
    cutout.thumbnail((max_side,max_side), Image.LANCZOS)
    shadow = Image.new("RGBA", (cutout.width+40, cutout.height+40), (0,0,0,0))
    alpha = cutout.split()[3]
    shadow_alpha = alpha.filter(ImageFilter.GaussianBlur(12))
    shadow.paste((0,0,0,160), (20,20), mask=shadow_alpha)
    bg=create_gradient_bg(OUTPUT_SIZE,preset["top"],preset["bottom"]).convert("RGBA")
    x=(OUTPUT_SIZE-cutout.width)//2
    y=(OUTPUT_SIZE-cutout.height)//2 + 10
    bg.alpha_composite(shadow, (x-20, y-10))
    bg.alpha_composite(cutout, (x, y))
    logo=load_logo(preset["logo_opacity"])
    if logo:
        bg.alpha_composite(logo,(OUTPUT_SIZE-logo.width-50, OUTPUT_SIZE-logo.height-50))
    out=io.BytesIO()
    bg.convert("RGB").save(out,format="JPEG",quality=96, subsampling=0)
    out.seek(0)
    return out.read()

def preset_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Dark",callback_data="preset_dark"),
         InlineKeyboardButton("Light",callback_data="preset_light")],
        [InlineKeyboardButton("Beige",callback_data="preset_beige")]
    ])

def order_kb(price=None):
    url=f"https://wa.me/{WHATSAPP_PHONE}?text=Здравствуйте! Хочу заказать товар."
    text = f"Заказать за {price} ₸" if price else "Заказать в WhatsApp"
    return InlineKeyboardMarkup([[InlineKeyboardButton(text,url=url)]])

async def start(update,context):
    uid=update.effective_user.id
    user_preset.setdefault(uid,"dark")
    await update.message.reply_text("Sheber бот готов! Отправь фото.", reply_markup=preset_kb())

async def preset_cmd(update,context):
    await update.message.reply_text("Выбери стиль:",reply_markup=preset_kb())

async def preset_cb(update,context):
    q=update.callback_query
    await q.answer()
    key=q.data.split("_")[1]
    user_preset[q.from_user.id]=key
    await q.edit_message_text(f"Пресет: {PRESETS[key]['name']}")

async def price_cmd(update,context):
    if not context.args:
        await update.message.reply_text("Использование: /price 25000")
        return
    try:
        price=int(context.args[0])
        user_price[update.effective_user.id]=price
        await update.message.reply_text(f"Цена: {price} ₸")
    except:
        await update.message.reply_text("Неверный формат")

async def handle_photo(update,context):
    uid=update.effective_user.id
    preset=user_preset.get(uid,"dark")
    price=user_price.get(uid)
    msg=update.message
    if msg.media_group_id:
        mgid=msg.media_group_id
        album_buffer.setdefault(mgid,[])
        album_buffer[mgid].append(msg)
        await asyncio.sleep(1.5)
        if album_buffer[mgid][0].message_id!= msg.message_id:
            return
        photos=album_buffer.pop(mgid)[:10]
        await msg.reply_text(f"Обрабатываю {len(photos)} фото...")
        for p in photos:
            f=await context.bot.get_file(p.photo[-1].file_id)
            buf=io.BytesIO()
            await f.download_to_memory(buf)
            res=process_image(buf.getvalue(),preset)
            await context.bot.send_photo(chat_id=msg.chat_id, photo=io.BytesIO(res),
                caption=f"{PRESETS[preset]['name']}"+(f"\n{price} ₸" if price else ""), reply_markup=order_kb(price))
        return
    await msg.reply_text("Обрабатываю...")
    f=await context.bot.get_file(msg.photo[-1].file_id)
    buf=io.BytesIO()
    await f.download_to_memory(buf)
    res=process_image(buf.getvalue(),preset)
    await msg.reply_photo(photo=io.BytesIO(res),
        caption=f"{PRESETS[preset]['name']}"+(f"\n{price} ₸" if price else ""), reply_markup=order_kb(price))

async def error_handler(update, context):
    print(f"Ошибка: {context.error}")

def main():
    if not TOKEN:
        print("Установи TELEGRAM_BOT_TOKEN"); return
    request = HTTPXRequest(connection_pool_size=20, connect_timeout=30, read_timeout=30, write_timeout=30, pool_timeout=30)
    app = Application.builder().token(TOKEN).request(request).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("preset",preset_cmd))
    app.add_handler(CommandHandler("price",price_cmd))
    app.add_handler(CallbackQueryHandler(preset_cb,pattern="^preset_"))
    app.add_handler(MessageHandler(filters.PHOTO,handle_photo))
    app.add_handler(MessageHandler(filters.Document.IMAGE,handle_photo))
    app.add_error_handler(error_handler)
    print("Sheber bot v3.2 запущен")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__=="__main__":
    main()