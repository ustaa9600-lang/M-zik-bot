# Gereksinim: Python 3.9+  |  pip install -U "discord.py>=2.7" "Pillow>=10.1"
# neran-dev-emojiler_2.zip dosyasını bu dosyanın yanına koy (adını değiştirme).

import os

# ================== AYARLAR ==================
PREFIX = os.getenv("PREFIX", "!")
PREFIXLER = (PREFIX, "V!", "v!")
SUNUCU_ID = int(os.getenv("SUNUCU_ID", "1586002466275729501"))  # Render Environment'a SUNUCU_ID ekle
DURUM = "discord.gg/varendev"  # botun "Oynuyor" kısmında görünecek yazı
ALT_YAZI = "Varen Development"  # yanıt kartlarının altındaki imza
EMOJI_ZIP = "neran-dev-emojiler 2.zip"
# =============================================

import gzip, shlex, urllib.parse, functools, hashlib, unicodedata, secrets, typing
import asyncio, base64, datetime, difflib, html, io, json, random, re, threading, time, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import aiohttp
import discord
from discord import app_commands, ui
from discord.ext import commands, tasks
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, ImageStat
import pytesseract

KLASOR = Path(__file__).resolve().parent
VERI = KLASOR / "veri.json"
RENK = 0x3B82F6

# kısa ad: (zip içindeki dosya, yedek emoji)
EMOJILER = {
    "baslik": ("scrim_komutlari.png", "🎮"), "onay": ("onay.gif", "✅"), "red": ("carpi.gif", "❌"),
    "sure": ("kumsaati.png", "⏳"), "kanal": ("kanal.png", "#️⃣"), "log": ("log.png", "📋"),
    "rol": ("tac.png", "👑"), "olustur": ("olustur.png", "➕"), "baslat": ("islem.png", "▶️"),
    "sifirla": ("yenile.png", "🔄"), "sil": ("copkutusu.png", "🗑️"), "sira": ("siralama.png", "📊"),
    "bilgi": ("bilgi.png", "ℹ️"), "uyari": ("unlem.png", "⚠️"), "ceza": ("yasak.png", "⛔"),
    "uye": ("uye.png", "👤"), "tarih": ("tarih.png", "📅"), "sebep": ("sebep.png", "📝"),
    "emoji": ("emojiekle.png", "😀"),
    "artir": ("ekle.png", "➕"), "azalt": ("eksi.png", "➖"), "bitir": ("hiz.png", "⚡"),
    "yetkili": ("yetkili.png", "🛡️"), "ileri": ("ileri.png", "⏩"), "kilit": ("kilit.png", "🔒"), "uyku": ("afk.png", "💤"),
    "kalem": ("duzenle.png", "📝"), "saat": ("saat.png", "🕒"), "geri": ("geri.png", "⏪"), "link": ("link.png", "🔗"),
    "herkes": ("members.png", "👥"), "gulen": ("emoji_141.png", "🙂"), "sayi": ("liste.png", "🔢"),
    "gonder": ("gonder.png", "📨"), "tag": ("tag_sistemi.png", "🏷️"), "yol": ("islemler.png", "🔀"),
    "rastgele": ("random.png", "🎲"), "dm": ("dm_islem.png", "✉️"), "durum": ("durum.png", "📶"),
    "acik": ("aktif.png", "🟢"), "kapali": ("deaktif.png", "🔴"),
}
E = {k: v[1] for k, v in EMOJILER.items()}

def veri_yukle():
    d = json.loads(VERI.read_text("utf-8")) if VERI.exists() else {}
    for k, v in {"ayar": {}, "confirm": {}, "cezalar": [], "vote": {}, "otorol": {}}.items():
        d.setdefault(k, v)
    return d

YENI_BASLANGIC = not VERI.exists()
D = veri_yukle()
VERI_KANAL_ID = int(os.getenv("VERI_KANAL_ID", "0"))  # gizli bir kanal: veriler buraya yedeklenir
YEDEK = {"ozet": None, "izinli": False}

def kaydet():
    gecici = VERI.with_suffix(".tmp")
    gecici.write_text(json.dumps(D, ensure_ascii=False, indent=2), "utf-8")
    os.replace(gecici, VERI)

def ayar(k, varsayilan=None):
    return D["ayar"].get(k, varsayilan)

def embed(baslik, metin="", ikon="baslik"):
    return discord.Embed(title=f"{E[ikon]} {baslik}", description=metin[:4096], color=RENK)

SAHIPLER = {int(x) for x in os.getenv("SAHIP_ID", "831185503175966760").split(",")}

def sahip(uid):
    return uid in SAHIPLER

def yetki(uye):
    """Bot sahibi her yetkiye sahip sayılır."""
    return discord.Permissions.all() if sahip(uye.id) else uye.guild_permissions

def izin(**istenen):
    async def kontrol(ctx):
        if sahip(ctx.author.id):
            return True
        var = ctx.channel.permissions_for(ctx.author)
        eksik = [a for a in istenen if not getattr(var, a)]
        if eksik:
            raise commands.MissingPermissions(eksik)
        return True
    return commands.check(kontrol)

def yetkili_mi(uye):
    return yetki(uye).administrator or any(r.id == ayar("scrim_rol") for r in uye.roles)

TEHLIKELI = {
    "administrator": "Yönetici", "manage_guild": "Sunucuyu Yönet", "manage_roles": "Rolleri Yönet",
    "manage_channels": "Kanalları Yönet", "ban_members": "Üyeleri Yasakla", "kick_members": "Üyeleri At",
    "manage_messages": "Mesajları Yönet", "manage_webhooks": "Webhookları Yönet",
    "moderate_members": "Üyelere Zaman Aşımı Uygula", "mention_everyone": "@everyone Etiketle",
}

def rol_uygun(rol, veren):
    """Yetki yükseltmeyi engeller. Sorun varsa açıklama döner."""
    p = rol.permissions
    if rol.is_default() or rol.managed:
        return "Bu rol kullanılamaz."
    herkes = rol.guild.default_role.permissions  # herkeste zaten olan izinler sayılmaz
    riskli = [ad for izin, ad in TEHLIKELI.items() if getattr(p, izin) and not getattr(herkes, izin)]
    if riskli:
        return f"{rol.name} rolünde şu izinler açık: {', '.join(riskli)}. Rol ayarlarından kapat."
    if rol >= rol.guild.me.top_role:
        return "Bot rolü bu rolün üstünde olmalı."
    if veren.id != rol.guild.owner_id and not sahip(veren.id) and rol >= veren.top_role:
        return "Kendi en yüksek rolünün altındaki bir rol seçmelisin."

async def rol_islem(uye, rol, ver=True):
    try:
        await (uye.add_roles if ver else uye.remove_roles)(rol, reason="Scrim botu")
        return True
    except discord.HTTPException:
        return False

async def gonder(kanal_id, **kw):
    kanal = bot.get_channel(kanal_id) if kanal_id else None
    if kanal:
        try:
            return await kanal.send(**kw)
        except discord.HTTPException:
            pass

def takim_adi(mesaj):
    metin = re.sub(r"<a?:\w+:\d+>|<[@#][!&]?\d+>", "", mesaj.content).strip()
    return metin.splitlines()[0].strip()[:80] if metin else ""

async def takim_mesajlari(kanal, eskiden=True):
    liste = [m async for m in kanal.history(limit=500, oldest_first=False)
             if not m.author.bot and not m.content.startswith(PREFIXLER) and takim_adi(m)]
    return liste[::-1] if eskiden else liste

async def satirlari_gonder(hedef, baslik, satirlar):
    parca = ""
    for s in satirlar:
        if len(parca) + len(s) > 3900:
            await hedef.send(embed=embed(baslik, parca))
            parca = ""
        parca += s + "\n"
    await hedef.send(embed=embed(baslik, parca or "Kayıt yok."))

def sure_coz(metin):
    """'1 saat 46 dakika 27 saniye', '30dk', '2sa', '1g' gibi süreleri saniyeye çevirir."""
    birim = {"gün": 86400, "g": 86400, "saat": 3600, "sa": 3600, "s": 3600,
             "dakika": 60, "dk": 60, "saniye": 1, "sn": 1}
    desen = r"(\d{1,5})\s*(gün|g|saniye|saat|sa|sn|s|dakika|dk)(?![a-zçğıöşü])"
    metin = metin.lower().strip()
    if not metin or re.sub(desen, "", metin).strip(" ,"):
        return None
    toplam = sum(int(n) * birim[b] for n, b in re.findall(desen, metin))
    return toplam if 0 < toplam <= 30 * 86400 else None

# ---------- Form alanları ----------
def kanal_alani(ad, aciklama=None):
    return ui.Label(text=ad, description=aciklama,
                    component=ui.ChannelSelect(channel_types=[discord.ChannelType.text]))

def rol_alani(ad, aciklama=None):
    return ui.Label(text=ad, description=aciklama, component=ui.RoleSelect())

def secim_alani(ad, secenekler, secili=None, aciklama=None):
    secili = secili or secenekler[0][0]
    ops = [discord.SelectOption(label=l, value=v, emoji=E[ikon], default=v == secili)
           for v, l, ikon in secenekler]
    return ui.Label(text=ad, description=aciklama, component=ui.Select(options=ops))

def radyo_alani(ad, secenekler, secili=None, aciklama=None):
    secili = secili or secenekler[0][0]
    ops = [discord.RadioGroupOption(label=l, value=v, default=v == secili) for v, l in secenekler]
    return ui.Label(text=ad, description=aciklama, component=ui.RadioGroup(options=ops))

def yazi_alani(ad, ornek, zorunlu=True, aciklama=None):
    return ui.Label(text=ad, description=aciklama,
                    component=ui.TextInput(placeholder=ornek, required=zorunlu, max_length=80))

async def hata_bildir(i, hata):
    print("Etkileşim hatası:", repr(hata))
    neden = "botun izinleri veya rol sırası yetersiz" if isinstance(hata, discord.Forbidden) else "beklenmeyen bir hata oluştu"
    try:
        gonder_fn = i.followup.send if i.response.is_done() else i.response.send_message
        await gonder_fn(f"İşlem yapılamadı: {neden}.", ephemeral=True)
    except discord.HTTPException:
        pass

async def gorunum_hatasi(self, i, hata, item):
    await hata_bildir(i, hata)

ui.View.on_error = ui.LayoutView.on_error = gorunum_hatasi

async def suresi_doldu(view):
    """Zaman aşımında butonları pasifleştirir."""
    for x in view.walk_children():
        if isinstance(x, (ui.Button, ui.Select, ui.RoleSelect, ui.ChannelSelect)):
            x.disabled = True
    try:
        await view.mesaj.edit(view=view)
    except (discord.HTTPException, AttributeError):
        pass

class Form(ui.Modal):
    async def on_error(self, i, hata):
        await hata_bildir(i, hata)

    def __init__(self, baslik, alanlar, islem):
        super().__init__(title=baslik)
        self.alanlar, self.islem = alanlar, islem
        for a in alanlar:
            self.add_item(a)

    async def on_submit(self, i):
        degerler = []
        for a in self.alanlar:
            c = a.component
            if isinstance(c, (ui.TextInput, ui.RadioGroup)):
                degerler.append(c.value or "")
            elif c.max_values > 1:
                degerler.append(list(c.values))
            else:
                degerler.append(c.values[0] if c.values else None)
        await i.response.defer(ephemeral=True, thinking=True)
        sonuc = await self.islem(i, *degerler)
        if isinstance(sonuc, ui.LayoutView):
            return await i.followup.send(view=sonuc, ephemeral=True)
        try:
            await i.followup.send(sonuc or f"{E['onay']} İşlem tamamlandı.", ephemeral=True)
        except discord.NotFound:
            pass  # kanal silinmiş olabilir (destek kapatma)

def goster(k, tip):
    v = ayar(k)
    if not v:
        return "Seçilmedi"
    if isinstance(v, list):
        return " ".join(f"<@&{x}>" for x in v)
    return f"<#{v}>" if tip == "kanal" else f"<@&{v}>"

BASLAT_NOTU = ("**İşlemi Başlat** butonuna bastığınızda ayar formu açılır. Formu gönderdiğinizde "
               "ayarlarınız kaydedilir ve işlem başlar.")

def uzun_alani(ad, deger="", aciklama=None, zorunlu=True):
    return ui.Label(text=ad, description=aciklama, component=ui.TextInput(
        style=discord.TextStyle.paragraph, default=deger[:1500] or None, max_length=1500, required=zorunlu))

def dolu_alani(ad, deger, zorunlu=False, aciklama=None):
    return ui.Label(text=ad, description=aciklama, component=ui.TextInput(
        default=str(deger)[:200] or None, max_length=200, required=zorunlu))

class Panel(ui.LayoutView):
    """Ayar paneli. icerik() -> (giriş metni, [(ikon, başlık, değer, açıklama)], alt not)"""
    def __init__(self, ctx, baslik, icerik, anahtarlar, form=None, etiket="İşlemi Başlat",
                 ikon="baslat", menu=None, baslat=None, gerekli=None, resim=None):
        super().__init__(timeout=900)
        self.ctx, self.baslik, self.icerik, self.anahtarlar = ctx, baslik, icerik, anahtarlar
        self.form, self.etiket, self.ikon = form, etiket, ikon
        self.menu, self.baslat, self.gerekli = menu, baslat, gerekli
        self.mesaj, self.resim = None, resim
        self.ciz()

    def ciz(self):
        self.clear_items()
        giris, alanlar, dip = self.icerik()
        parca = [ui.TextDisplay(f"## {E['baslik']} {self.ctx.guild.name} {self.baslik} {E['bilgi']}\n{giris}")]
        for ikon, ad, deger, aciklama in alanlar:
            parca += [ui.Separator(), ui.TextDisplay(f"{E[ikon]} **{ad}:** {deger}\n{aciklama}")]
        if self.resim:
            parca += [ui.Separator(), ui.MediaGallery(discord.MediaGalleryItem("attachment://onizleme.png"))]
        parca += [ui.Separator(), ui.TextDisplay(dip), ui.Separator()]
        if self.menu:
            anahtar, secim = self.menu()

            async def secildi(i):
                v = secim.values[0]
                if anahtar == "scrim_rol":
                    if not yetki(i.user).administrator or v.is_default():
                        return await i.response.send_message(
                            "Bu rolü yalnızca yöneticiler ayarlayabilir, @everyone seçilemez.", ephemeral=True)
                D["ayar"][anahtar] = v.id
                kaydet()
                self.ciz()
                await i.response.edit_message(view=self, attachments=self.ekler())

            secim.callback = secildi
            parca.append(ui.ActionRow(secim))
        if self.form or self.baslat:
            kapali = bool(self.gerekli) and not ayar(self.gerekli)
            parca.append(ui.ActionRow(buton(self.etiket, self.ikon, self.ac, disabled=kapali)))
        bos = not any(k in D["ayar"] for k in self.anahtarlar)
        parca.append(ui.ActionRow(buton("Ayarları Sıfırla", "sifirla", self.sifirla, disabled=bos),
                                  buton("Mesajı Sil", "sil", self.kaldir)))
        self.add_item(ui.Container(*parca, accent_colour=MAVI))

    async def on_timeout(self):
        await suresi_doldu(self)

    def ekler(self):
        return [self.resim()] if self.resim else []

    async def yenile(self):
        self.ciz()
        try:
            await self.mesaj.edit(view=self, attachments=self.ekler())
        except discord.HTTPException:
            pass

    async def interaction_check(self, i):
        if i.user.id == self.ctx.author.id:  # yetki komutta denetlendi
            return True
        await i.response.send_message("Bu paneli yalnızca açan yetkili kullanabilir.", ephemeral=True)
        return False

    async def ac(self, i):
        if self.baslat:
            await i.response.defer(ephemeral=True, thinking=True)
            await i.followup.send(await self.baslat(i), ephemeral=True)
            return await self.yenile()
        modal = self.form()
        asil = modal.islem

        async def islem(it, *degerler):
            sonuc = await asil(it, *degerler)
            await self.yenile()
            return sonuc

        modal.islem = islem
        await i.response.send_modal(modal)

    async def sifirla(self, i):
        for k in self.anahtarlar:
            D["ayar"].pop(k, None)
        kaydet()
        renk_uygula()
        self.ciz()
        await i.response.edit_message(view=self, attachments=self.ekler())

    async def kaldir(self, i):
        await i.response.defer()
        await i.message.delete()

async def panel(ctx, *args, **kw):
    view = Panel(ctx, *args, **kw)
    view.mesaj = await ctx.send(view=view, files=view.ekler())

# ---------- Kalıcı butonlar ----------
MAVI = 0x00BFFF

def buton(etiket, ikon, fn, stil=discord.ButtonStyle.secondary, **kw):
    b = ui.Button(label=etiket, emoji=E[ikon], style=stil, **kw)
    if fn:
        b.callback = fn
    return b

def kart(metin, resim=None, renk=None, imza=True):
    renk = renk or MAVI
    if imza:
        metin += f"\n\n-# {ALT_YAZI} | <t:{int(time.time())}:f>"
    ic = ui.Section(ui.TextDisplay(metin), accessory=ui.Thumbnail(resim)) if resim else ui.TextDisplay(metin)
    view = ui.LayoutView()
    view.add_item(ui.Container(ic, accent_colour=renk))
    return view

def sunucu_resmi(guild):
    return (guild.icon or bot.user.display_avatar).url

def yazi_tipi(boyut):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", boyut)
    except OSError:
        return ImageFont.load_default(boyut)

def yaz(ciz, x, y, metin, font, renk, ortala=False):
    """İ harfini her yazı tipinde doğru çizmek için noktayı elle ekler."""
    duz = metin.replace("İ", "I")
    if ortala:
        x -= ciz.textlength(duz, font=font) / 2
    ciz.text((x, y), duz, font=font, fill=renk)
    for n, harf in enumerate(metin):
        if harf == "İ":
            x0 = x + ciz.textlength(duz[:n], font=font)
            sol, ust, sag, _ = ciz.textbbox((x0, y), "I", font=font)
            c, orta = max(2, font.size // 9), (sol + sag) / 2
            ciz.ellipse((orta - c / 2, ust - c * 1.6, orta + c / 2, ust - c * 0.6), fill=renk)

async def confirm_resmi(guild, c):
    img = Image.new("RGBA", (1040, 385), (22, 25, 45, 255))
    ciz = ImageDraw.Draw(img)
    yaz(ciz, 520, 90, ALT_YAZI.split()[0].lower(), yazi_tipi(190), (32, 36, 62), True)
    x = 40
    if guild.icon:
        try:
            veri = await guild.icon.replace(size=64, static_format="png").read()
            logo = Image.open(io.BytesIO(veri)).convert("RGBA").resize((48, 48))
            img.paste(logo, (40, 32), logo)
            x = 104
        except (discord.HTTPException, OSError):
            pass
    yaz(ciz, x, 40, guild.name[:30], yazi_tipi(28), (255, 255, 255))
    yaz(ciz, 860, 46, "CONFİRM", yazi_tipi(20), (140, 145, 170))
    evet, hayir = set(c["evet"]), set(c.get("hayir", []))
    kutular = (("KATILIYORUM", len(evet), (46, 204, 113)),
               ("BEKLENİYOR", len(set(c["uyeler"]) - evet - hayir), (120, 135, 165)),
               ("KATILMIYORUM", len(hayir), (231, 76, 60)))
    for n, (ad, sayi, renk) in enumerate(kutular):
        orta = 250 + n * 270
        yaz(ciz, orta, 195, str(sayi), yazi_tipi(72), (255, 255, 255), True)
        oran = sayi / max(1, sum(k[1] for k in kutular))
        ciz.rounded_rectangle((orta - 90, 295, orta + 90, 309), 7, fill=(45, 50, 78))
        if sayi:
            ciz.rounded_rectangle((orta - 90, 295, orta - 90 + max(14, round(180 * oran)), 309), 7, fill=renk)
        yaz(ciz, orta, 320, ad, yazi_tipi(20), (170, 175, 200), True)
        yaz(ciz, orta, 348, f"%{round(oran * 100)}", yazi_tipi(20), renk, True)
    cikti = io.BytesIO()
    img.save(cikti, "PNG")
    cikti.seek(0)
    return discord.File(cikti, "confirm.png")

class ConfirmMesaj(ui.LayoutView):
    """Confirm mesajı. Butonlar bot yeniden başlasa da çalışır."""
    def __init__(self, guild=None, c=None, bitti=False):
        super().__init__(timeout=None)
        c = c or {"evet": [], "hayir": [], "uyeler": [], "bitis": 0}
        ad = guild.name if guild else ""
        alt = "Confirm sona erdi." if bitti else f"Confirm <t:{c['bitis']}:R> sona erecek."
        self.add_item(ui.Container(
            ui.TextDisplay(f"### {E['baslik']} {ad} confirm\n"
                           "Scrime katılıp katılmayacağınızı aşağıdaki butonlarla belirtin."),
            ui.MediaGallery(discord.MediaGalleryItem("attachment://confirm.png")),
            ui.TextDisplay(alt),
            ui.Separator(),
            ui.ActionRow(
                buton("Katılıyorum", "onay", self.evet, discord.ButtonStyle.success,
                      custom_id="confirm:evet", disabled=bitti),
                buton("Katılmıyorum", "red", self.hayir, discord.ButtonStyle.danger,
                      custom_id="confirm:hayir", disabled=bitti)),
            ui.ActionRow(buton("Yetkili İşlemleri", "yetkili", self.yetkili,
                               custom_id="confirm:yetkili", disabled=bitti)),
            accent_colour=MAVI))

    async def evet(self, i):
        await cevapla(i, "evet")

    async def hayir(self, i):
        await cevapla(i, "hayir")

    async def yetkili(self, i):
        if not yetkili_mi(i.user):
            return await i.response.send_message("Bu menü yalnızca yetkililer içindir.", ephemeral=True)
        await i.response.send_message(view=YetkiliMenu(str(i.message.id)), ephemeral=True)

async def confirm_guncelle(guild, mid, c, bitti=False):
    kanal = guild.get_channel(c.get("kanal", 0))
    if kanal:
        try:
            await kanal.get_partial_message(int(mid)).edit(view=ConfirmMesaj(guild, c, bitti),
                                                           attachments=[await confirm_resmi(guild, c)])
        except discord.HTTPException:
            pass

async def cevapla(i, secim):
    mid = str(i.message.id)
    c = D["confirm"].get(mid)
    if not c or c["bitis"] <= time.time():
        return await i.response.send_message("Bu confirm sona erdi.", ephemeral=True)
    c.setdefault("hayir", [])
    c.setdefault("kanal", i.channel.id)
    uid, rol = i.user.id, i.guild.get_role(c["rol"])
    # "Katılmıyorum" diyenin rolü alınmış olur, yanıtını geri alabilsin
    if not rol or (rol not in i.user.roles and uid not in c["hayir"]):
        return await i.response.send_message("Bu confirm için pass rolün yok.", ephemeral=True)
    await i.response.defer(ephemeral=True, thinking=True)
    geri_al = uid in c[secim]
    ver_rol = secim == "evet" or geri_al
    if (rol in i.user.roles) != ver_rol and not await rol_islem(i.user, rol, ver_rol):
        return await i.followup.send("Rolün güncellenemedi, yetkiliye bildir.", ephemeral=True)
    for liste in (c["evet"], c["hayir"]):
        if uid in liste:
            liste.remove(uid)
    if not geri_al:
        c[secim].append(uid)
    if uid not in c["uyeler"]:
        c["uyeler"].append(uid)
    kaydet()

    ad = "Katılıyorum" if secim == "evet" else "Katılmıyorum"
    ikon = "onay" if secim == "evet" else "red"
    niyet = "katılacağını" if secim == "evet" else "katılmayacağını"
    if geri_al:
        yanit = f"{E['sifirla']} **\"{ad}\"** yanıtını geri aldın."
        log = f"{i.user.mention} kullanıcısı, **{ad}** yanıtını geri aldı."
    else:
        yanit = (f"{E[ikon]} **\"{ad}\"** butonuna basarak scrime {niyet} belirttin. "
                 "Fikrini değiştirirsen confirm bitmeden aynı butona yeniden basarak yanıtını geri alabilirsin.")
        log = f"{i.user.mention} kullanıcısı, **{ad}** butonuna basarak scrime {niyet} belirtti."
    await i.followup.send(view=kart(yanit, sunucu_resmi(i.guild)), ephemeral=True)
    renk = 0x2ECC71 if secim == "evet" else 0xE74C3C
    await gonder(c["log"], view=kart(f"### {E[ikon]} {ad}\n{log}", i.user.display_avatar.url, renk, False))
    await confirm_guncelle(i.guild, mid, c)

async def confirm_bitir(guild, mid):
    c = D["confirm"].pop(mid, None)
    if not c:
        return
    kaydet()
    rol, alinan = guild.get_role(c["rol"]), []
    for uid in set(c["uyeler"]) - set(c["evet"]):
        uye = guild.get_member(uid)
        if rol and uye and rol in uye.roles and await rol_islem(uye, rol, False):
            alinan.append(uye.mention)
    await confirm_guncelle(guild, mid, c, True)
    metin = f"### {E['log']} Confirm Bitti\nPass rolü alınanlar: " + (" ".join(alinan) or "yok")
    await gonder(c["log"], view=kart(metin[:3900], imza=False))

class YetkiliMenu(ui.LayoutView):
    def __init__(self, mid):
        super().__init__(timeout=300)
        self.mid = mid
        satirlar = (
            ("artir", "Süreyi Artır", "Confirme süre eklersiniz.", "Artır", self.artir),
            ("azalt", "Süreyi Azalt", "Confirmin süresini kısaltırsınız.", "Azalt", self.azalt),
            ("bitir", "Confirmi Şimdi Bitir", "Süreyi beklemeden confirmi sonlandırırsınız.", "Bitir", self.bitir),
            ("bilgi", "Katılan Kullanıcıları Gör", "Kimin ne yanıt verdiğini listeler.", "Göster", self.goster),
        )
        parcalar = [ui.TextDisplay(f"## {E['yetkili']} Yetkili İşlemleri\n"
                                   f"{E['ileri']} Yapmak istediğiniz işlemin yanındaki butona basın.")]
        for ikon, baslik, aciklama, etiket, fn in satirlar:
            parcalar += [ui.Separator(), ui.Section(ui.TextDisplay(f"{E[ikon]} **{baslik}**\n{aciklama}"),
                                                    accessory=buton(etiket, ikon, fn))]
        self.add_item(ui.Container(*parcalar, accent_colour=MAVI))

    async def interaction_check(self, i):
        if yetkili_mi(i.user) and self.mid in D["confirm"]:
            return True
        await i.response.send_message("Confirm sona erdi veya yetkin yok.", ephemeral=True)
        return False

    async def sure_degistir(self, i, yon):
        async def uygula(it, metin):
            c, saniye = D["confirm"].get(self.mid), sure_coz(metin)
            if not c:
                return "Confirm sona erdi."
            if not saniye:
                return "Süre hatalı. Örnek: 5 dakika"
            c["bitis"] = max(int(time.time()) + 5, c["bitis"] + yon * saniye)
            kaydet()
            await confirm_guncelle(it.guild, self.mid, c)
            return f"{E['onay']} Yeni bitiş: <t:{c['bitis']}:R>"

        baslik = "Süreyi Artır" if yon > 0 else "Süreyi Azalt"
        await i.response.send_modal(Form(baslik, [yazi_alani("Süre", "5 dakika")], uygula))

    async def artir(self, i):
        await self.sure_degistir(i, 1)

    async def azalt(self, i):
        await self.sure_degistir(i, -1)

    async def bitir(self, i):
        await i.response.defer(ephemeral=True, thinking=True)
        await confirm_bitir(i.guild, self.mid)
        await i.followup.send(f"{E['onay']} Confirm bitirildi.", ephemeral=True)

    async def goster(self, i):
        c = D["confirm"][self.mid]
        hayir = c.get("hayir", [])
        gruplar = (("Katılıyorum", c["evet"]), ("Katılmıyorum", hayir),
                   ("Bekleniyor", [u for u in c["uyeler"] if u not in c["evet"] and u not in hayir]))
        metin = "\n\n".join(f"**{ad} ({len(l)})**\n" + (" ".join(f"<@{u}>" for u in l[:50]) or "yok")
                            for ad, l in gruplar)
        await i.response.send_message(view=kart(metin[:3900], imza=False), ephemeral=True)

class OtoRolButonu(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.al.emoji = E["rol"]

    @ui.button(label="Takım Adını Yaz", style=discord.ButtonStyle.primary, custom_id="otorol:al")
    async def al(self, i, _):
        rol = i.guild.get_role(D["otorol"].get(str(i.message.id), 0))
        if not rol:
            return await i.response.send_message("Bu kurulum artık geçerli değil.", ephemeral=True)

        async def ver(it, ad):
            if not await rol_islem(it.user, rol):
                return "Rol verilemedi, yetkiliye bildir."
            return f"{E['onay']} **{discord.utils.escape_markdown(ad)}** kaydedildi, {rol.mention} verildi."

        await i.response.send_modal(Form("Takım Kaydı", [yazi_alani("Takım adı", "Takım adın")], ver))

# ---------- Veri yedeği ----------
def veri_birlestir(yeni):
    """Mevcut sözlükleri yerinde günceller (TABLO gibi başvurular geçerli kalır)."""
    for k, v in yeni.items():
        if isinstance(D.get(k), dict):
            D[k].clear()
            D[k].update(v)
        else:
            D[k] = v

async def veri_geri_yukle():
    if not VERI_KANAL_ID:
        return print("UYARI: VERI_KANAL_ID yok; veriler yeniden deploy'da silinebilir.")
    try:
        kanal = await bot.fetch_channel(VERI_KANAL_ID)
        if YENI_BASLANGIC:
            async for m in kanal.history(limit=20):
                if m.author.id == bot.user.id and m.attachments and m.attachments[0].filename in YEDEK_ADLARI:
                    ham = await m.attachments[0].read()
                    veri_birlestir(json.loads(gzip.decompress(ham) if ham[:2] == b"\x1f\x8b" else ham))
                    kaydet()
                    print("Veriler yedekten geri yüklendi.")
                    break
        YEDEK["izinli"] = True  # geri yükleme başarısızsa boş veri yedeğin üzerine yazılmaz
    except (discord.HTTPException, ValueError, OSError) as hata:
        print(f"Veri yedeği okunamadı: {hata!r}")

YEDEK_ADLARI = ("veri.json.gz", "veri.json")

def yedek_paketi(icerik):
    paket = gzip.compress(icerik, mtime=0)
    if len(paket) > 8_000_000:  # konuşma dökümleri yedeğe sığmıyorsa çıkar
        kucuk = json.loads(icerik)
        kucuk.pop("dokumler", None)
        paket = gzip.compress(json.dumps(kucuk, ensure_ascii=False).encode(), mtime=0)
    return paket

async def veri_yedekle():
    if not YEDEK["izinli"] or not VERI.exists():
        return
    icerik = VERI.read_bytes()
    ozet = hashlib.sha256(icerik).hexdigest()
    if ozet == YEDEK["ozet"]:
        return
    kanal = await bot.fetch_channel(VERI_KANAL_ID)
    await kanal.send(file=discord.File(io.BytesIO(yedek_paketi(icerik)), "veri.json.gz"))
    YEDEK["ozet"] = ozet
    eskiler = [m async for m in kanal.history(limit=30)
               if m.author.id == bot.user.id and m.attachments and m.attachments[0].filename in YEDEK_ADLARI]
    for m in eskiler[5:]:
        await m.delete()

@tasks.loop(minutes=2)
async def yedek_dongusu():
    try:
        await veri_yedekle()
    except (discord.HTTPException, OSError) as hata:
        print(f"Veri yedeklenemedi: {hata!r}")

def guvenli(fn):
    """Döngüdeki bir hata döngüyü kalıcı olarak durdurmasın."""
    @functools.wraps(fn)
    async def sar():
        try:
            await fn()
        except Exception as hata:
            print(f"Döngü hatası ({fn.__name__}): {hata!r}")
    return sar

class KartContext(commands.Context):
    async def send(self, content=None, **kw):
        ham = self.command is not None and self.command.name == "yaz"
        if content and not ham and not any(k in kw for k in ("embed", "view", "file", "files")):
            metin = str(content)[:4000]
            renk = 0x2ECC71 if metin.startswith(E["onay"]) else 0xED4245 if metin.startswith((E["uyari"], E["red"])) else MAVI
            e = discord.Embed(description=metin, color=renk)
            e.set_author(name=self.guild.name, icon_url=sunucu_resmi(self.guild))
            e.set_footer(text=ALT_YAZI, icon_url=bot.user.display_avatar.url)
            return await super().send(embed=e, **kw)
        return await super().send(content, **kw)

class ScrimBot(commands.Bot):
    async def get_context(self, message, *, cls=KartContext):
        return await super().get_context(message, cls=cls)

    async def setup_hook(self):
        await emojileri_yukle()
        await veri_geri_yukle()
        renk_uygula()
        yedek_dongusu.start()
        self.add_view(ConfirmMesaj())
        self.add_view(OtoRolButonu())
        self.add_view(BasvuruButonu())
        self.add_view(BasvuruKarar())
        self.add_view(KayitButonu())
        self.add_view(DestekAc())
        self.add_view(DestekIslem())
        self.add_view(Degerlendirme())
        self.add_dynamic_items(RolButon)
        await slash_kaydet()
        oto_yedek.start()
        destek_otomasyon.start()
        sureler.start()
        sureli_kontrol.start()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
bot = ScrimBot(command_prefix=PREFIXLER, intents=intents, help_command=None,
               activity=discord.Game(name=DURUM),
               allowed_mentions=discord.AllowedMentions.none())

async def emojileri_yukle():
    """Zip'teki görselleri botun uygulama emojisi olarak bir kez yükler."""
    mevcut = {e.name: e for e in await bot.fetch_application_emojis()}
    yol = KLASOR / EMOJI_ZIP
    arsiv = zipfile.ZipFile(yol) if yol.exists() else None
    for anahtar, (dosya, _) in EMOJILER.items():
        ad = dosya.rsplit(".", 1)[0]
        try:
            emoji = mevcut.get(ad)
            if not emoji and arsiv:
                ic = next((n for n in arsiv.namelist() if n.split("/")[-1] == dosya), None)
                if ic:
                    emoji = await bot.create_application_emoji(name=ad, image=arsiv.read(ic))
            if emoji:
                E[anahtar] = str(emoji)
        except discord.HTTPException as hata:
            print(f"Emoji yüklenemedi: {dosya} ({hata})")
    if arsiv:
        arsiv.close()

# ---------- Tek sunucu kilidi ----------
async def sunucudan_ayril(guild):
    kisi = None
    try:  # "Denetim Kaydını Görüntüle" izni varsa ekleyen kişi bulunur
        async for kayit in guild.audit_logs(limit=10, action=discord.AuditLogAction.bot_add):
            if kayit.target and kayit.target.id == bot.user.id:
                kisi = kayit.user
                break
    except discord.HTTPException:
        pass
    try:
        kisi = kisi or await bot.fetch_user(guild.owner_id)
        await kisi.send(embed=embed("Tek Sunucu Botu",
            f"Merhaba! Bu bot tek bir sunucu için yapıldı, bu yüzden **{guild.name}** "
            "sunucusunda kullanılamaz. Sunucudan otomatik olarak ayrılıyorum.", "uyari"))
    except discord.HTTPException:
        pass  # DM kapalı olabilir
    await guild.leave()

@bot.event
async def on_guild_join(guild):
    if guild.id != SUNUCU_ID:
        await sunucudan_ayril(guild)

@bot.event
async def on_ready():
    if not bot.get_guild(SUNUCU_ID):
        print(f"UYARI: SUNUCU_ID ({SUNUCU_ID}) sunucusunda değilim. ID yanlış olabilir, hiçbir sunucudan ayrılmıyorum.")
        return
    for g in list(bot.guilds):
        if g.id != SUNUCU_ID:
            await sunucudan_ayril(g)
    print(f"{bot.user} hazır.")

@bot.check
async def genel_kontrol(ctx):
    if not ctx.guild or ctx.guild.id != SUNUCU_ID:
        return False
    ad = ctx.command.name
    if ad in SISTEM_KOMUTLARI:
        if not kullanabilir(ctx.author):
            return False
        kanal = ayar("k_komut")
        if (not sahip(ctx.author.id) and ad != "oto-logo-yukle" and kanal and ctx.guild.get_channel(kanal) and ctx.channel.id != kanal):
            await ctx.reply(embed=scrim_karti(ctx.guild, f"{E['red']} `{ctx.prefix}{ctx.invoked_with}` komutunu "
                f"yalnızca <#{kanal}> kanalında kullanabilirsiniz.", baslik="Bu komut bu kanalda kullanılamaz."))
            return False
        return True
    return ad not in SCRIM_KOMUTLARI or yetkili_mi(ctx.author)

@bot.event
async def on_command_error(ctx, hata):
    if isinstance(hata, commands.CheckFailure) and not isinstance(hata, commands.MissingPermissions):
        yetkisiz = (ctx.command and ((ctx.command.name in SCRIM_KOMUTLARI and not yetkili_mi(ctx.author))
                    or (ctx.command.name in SISTEM_KOMUTLARI and not kullanabilir(ctx.author))))
        if yetkisiz:
            await ctx.send(f"{E['uyari']} Bu komut için scrim yetkin yok.", delete_after=8)
        elif ctx.message.id in SLASH_MESAJLARI:
            await ctx.send(f"{E['uyari']} Bu komutu burada kullanamazsın.")
        return
    if isinstance(hata, commands.MissingPermissions):
        return await ctx.send(f"{E['uyari']} " + T("Bu komut için yetkin yok.", "You don't have permission."))
    if isinstance(hata, (commands.CommandNotFound, commands.CheckFailure)):
        return
    if isinstance(hata, commands.UserInputError):
        return await ctx.send(f"{E['uyari']} " + T("Eksik veya hatalı kullanım", "Wrong usage") + f": `{PREFIX}yardım {ctx.command.name}`")
    print("Komut hatası:", repr(hata))
    await ctx.send(f"{E['uyari']} İşlem yapılamadı, botun izinlerini kontrol et.")

# ---------- 1) Scrim rol ----------
@bot.command(name="scrim-rol")
@izin(administrator=True)
async def scrim_rol(ctx):
    def icerik():
        return ("Scrim komutlarını kullanabilecek rolü belirlemenizi sağlar. Bu role sahip kullanıcılar tüm "
                "scrim komutlarını çalıştırabilir ve panellerdeki butonları kullanabilir.",
                [("rol", "Yetkili Rolü", goster("scrim_rol", "rol"),
                  "Scrim komutlarını kullanabilecek roldür.")],
                "Rolü aşağıdaki menüden seçebilirsiniz. Yönetici yetkisine sahip kullanıcılar bu rol olmadan "
                "da tüm scrim komutlarını kullanabilir.")

    await panel(ctx, "Scrim Yetkilisi Rolü", icerik, ["scrim_rol"],
                menu=lambda: ("scrim_rol", ui.RoleSelect(placeholder="Scrim Yetkilisi Rolü")))

# ---------- 2) Confirm ----------
@bot.command(name="confirm")
async def confirm(ctx):
    async def olustur(i, kanal, log, rol, sure):
        saniye = sure_coz(sure)
        kanal, rol = i.guild.get_channel(kanal.id), i.guild.get_role(rol.id)
        if not saniye:
            return "Süre hatalı. Örnek: 1 saat 46 dakika 27 saniye"
        if hata := rol_uygun(rol, i.user):
            return hata
        D["ayar"].update(c_kanal=kanal.id, c_log=log.id, c_rol=rol.id)
        c = {"kanal": kanal.id, "rol": rol.id, "log": log.id, "bitis": int(time.time()) + saniye,
             "evet": [], "hayir": [], "uyeler": [m.id for m in rol.members]}
        msg = await kanal.send(view=ConfirmMesaj(i.guild, c), file=await confirm_resmi(i.guild, c))
        D["confirm"][str(msg.id)] = c
        kaydet()
        sonuc = kart(f"{E['onay']} Confirm başarıyla başlatıldı ve mesajı kanala gönderildi. Kullanıcılar "
                     "butonlara basarak yanıt verebilir. Süre dolduğunda ya da confirm elle bitirildiğinde "
                     "yanıt vermeyenlerden pass rolü alınır.", sunucu_resmi(i.guild))
        sonuc.add_item(ui.ActionRow(buton("Confirm Mesajına Git", "link", None,
                                          discord.ButtonStyle.link, url=msg.jump_url)))
        return sonuc

    form = lambda: Form("Confirm Oluştur", [
        kanal_alani("Confirmin Açılacağı Kanal", "Confirm mesajı bu kanala gönderilir."),
        kanal_alani("Confirm Log Kanalı", "Butona basanlar ve rolü alınanlar bu kanala yazılır."),
        rol_alani("Pass Rolü", "Katılmayanlardan ve yanıt vermeyenlerden bu rol alınır."),
        yazi_alani("Confirm Süresi", "1 saat 46 dakika 27 saniye", True, "Confirm ne kadar açık kalsın."),
    ], olustur)

    def icerik():
        return ("Belirli bir süre boyunca geçerli olacak bir confirm oluşturmanızı sağlar. Bu süre içinde "
                "kullanıcılar **Katılıyorum** veya **Katılmıyorum** seçeneklerinden birini seçebilir.\n"
                f"- {E['onay']} **Katılıyorum** seçeneğini işaretleyen kullanıcılara herhangi bir işlem uygulanmaz.\n"
                f"- {E['red']} **Katılmıyorum** seçeneğini işaretleyen kullanıcıların **pass** rolü üzerlerinden alınır.\n"
                f"- {E['sure']} Belirlenen süre içerisinde herhangi bir yanıt vermeyen kullanıcıların da "
                "**pass** rolü otomatik olarak alınır.",
                [("kanal", "Confirm Kanalı", goster("c_kanal", "kanal"),
                  "Confirm mesajının gönderileceği kanaldır. Bu kanalı görebilen tüm kullanıcılar oylamaya katılabilir."),
                 ("log", "Log Kanalı", goster("c_log", "kanal"),
                  "Butonlara basan her kullanıcı bu kanala kaydedilir. Confirm bittiğinde pass rolü alınan "
                  "kullanıcılar da bu kanala yazılır."),
                 ("rol", "Pass Rolü", goster("c_rol", "rol"),
                  "Süre dolduğunda confirme yanıt vermeyen kullanıcılardan alınacak roldür. **Katılmıyorum** "
                  "diyen kullanıcılardan ise hemen alınır.")],
                f"{E['olustur']} **Confirm Oluştur** butonuna bastığınızda ayar formu açılır. Confirmin süresi "
                "kaydedilmez, her confirm oluşturduğunuzda formda yeniden girmeniz gerekir.")

    await panel(ctx, "Confirm Kurulumu", icerik, ["c_kanal", "c_log", "c_rol"], form,
                "Confirm Oluştur", "olustur")

# ---------- 3) Oto pass ----------
SIRALAMA = [("eski", "Mesaj Atılma Tarihine Göre (En Eskiden En Yeniye)", "tarih"),
            ("yeni", "Mesaj Atılma Tarihine Göre (En Yeniden En Eskiye)", "tarih"),
            ("rastgele", "Rastgele Sıralama", "rastgele")]

def secenek(deger):
    _, ad, ikon = next(x for x in SIRALAMA if x[0] == deger)
    return f"{E[ikon]} {ad}"

async def sirali(kanal, sira):
    liste = await takim_mesajlari(kanal, sira != "yeni")
    if sira == "rastgele":
        random.shuffle(liste)
    return liste

@bot.command(name="oto-pass")
async def oto_pass(ctx):
    modlar = {"herkes": "Kanalda mesaj yazan herkes", "emoji": "Mesajında belirli bir emoji tepkisi bulunanlar"}

    def icerik():
        return ("Bulunduğunuz kanaldaki takım mesajlarına göre kullanıcılara toplu şekilde **pass** rolü "
                f"vermenizi sağlar.\n- {E['herkes']} Kanala mesaj gönderen tüm kullanıcılara pass verebilirsiniz.\n"
                f"- {E['gulen']} Ya da yalnızca mesajına belirlediğiniz emojiyle tepki verilmiş kullanıcılara "
                "pass verebilirsiniz.",
                [("rol", "Verilecek Pass Rolü", goster("p_rol", "rol"),
                  "Seçilen kullanıcılara verilecek pass rolüdür."),
                 ("sira", "Pass Kimlere Verilecek", modlar[ayar("p_mod", "herkes")],
                  "Pass rolünün hangi kullanıcılara verileceğini belirler."),
                 ("gulen", "Aranan Emoji", ayar("p_emoji") or "Seçilmedi",
                  "Yalnızca mesajında bu emojiyle tepki bulunanlara pass verirken kullanılır. Diğer seçenekte "
                  "bu ayar dikkate alınmaz.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, rol, mod, emoji):
        rol, emoji = i.guild.get_role(rol.id), emoji.strip()
        if hata := rol_uygun(rol, i.user):
            return hata
        if mod == "emoji" and not emoji:
            return "Emoji modunda aranacak emojiyi yazmalısın."
        D["ayar"].update(p_rol=rol.id, p_mod=mod, p_emoji=emoji)
        kaydet()
        idler = set()
        for m in await takim_mesajlari(i.channel):
            if mod == "herkes" or any(str(x.emoji) == emoji for x in m.reactions):
                idler.add(m.author.id)
        sayi = 0
        for uid in idler:
            uye = i.guild.get_member(uid)
            if uye and not uye.bot:
                sayi += await rol_islem(uye, rol)
        return f"{E['onay']} {sayi} kişiye pass verildi."

    form = lambda: Form("Otomatik Pass Ver", [
        rol_alani("Pass Rolü", "Seçilen kullanıcılara bu rol verilir."),
        radyo_alani("Otomatik Pass Verme Filtresi", list(modlar.items()), ayar("p_mod"), "Pass kimlere verilsin."),
        yazi_alani("Pass Emojisi (Opsiyonel)", "Örn: ✅", False,
                   "Yalnızca emoji tepkisi filtresi seçiliyken gerekli."),
    ], baslat)
    await panel(ctx, "Otomatik Pass", icerik, ["p_rol", "p_mod", "p_emoji"], form)

# ---------- 4) Pass devir ----------
@bot.command(name="pass-devir")
async def pass_devir(ctx):
    def icerik():
        durum = f"{E['acik']} Açık" if ayar("d_acik") else f"{E['kapali']} Kapalı"
        return ("Kullanıcıların **pass** rollerini birbirlerine devredebilmesini sağlar. Seçtiğiniz kanalda bir "
                "kullanıcıyı etiketleyen kişi, passını o kullanıcıya aktarmış olur.\n"
                f"- {E['azalt']} Etiketi gönderen kullanıcının pass rolleri üzerinden alınır.\n"
                f"- {E['artir']} Etiketlenen kullanıcıya aynı roller verilir.\n"
                f"- {E['rol']} Seçtiğiniz rollerden yalnızca kullanıcının üzerinde bulunanlar aktarılır.",
                [("kanal", "Takip Edilecek Kanal", goster("d_kanal", "kanal"),
                  "Devir işleminin yapılacağı kanaldır. Bu kanalda birini etiketleyen kullanıcının passı "
                  "etiketlediği kişiye aktarılır."),
                 ("rol", "Devredilecek Roller", goster("d_roller", "rol"),
                  "Devir sırasında el değiştirecek rollerdir. En fazla 25 rol seçebilirsiniz."),
                 ("durum", "Sistem Durumu", durum,
                  "Sistemin açık ya da kapalı olduğunu gösterir. Kapalıyken kanaldaki etiketler işleme alınmaz.")],
                f"**Sistem Durumu** butonuna bastığınızda ayar formu açılır. Sistemi kapatmanız ayarlarınızı "
                f"silmez. Ayarları temizlemek için {E['sifirla']} **Ayarları Sıfırla** butonunu kullanmanız gerekir.")

    async def baslat(i, kanal, roller, durum):
        roller = [i.guild.get_role(x.id) for x in roller]
        for rol in roller:
            if hata := rol_uygun(rol, i.user):
                return hata
        D["ayar"].update(d_kanal=kanal.id, d_roller=[x.id for x in roller], d_acik=durum == "ac")
        kaydet()

    def form():
        roller = ui.Label(text="Devredilecek Roller", component=ui.RoleSelect(max_values=25))
        return Form("Pass Devir", [kanal_alani("Takip Edilecek Kanal"), roller,
                    radyo_alani("Sistem Durumu", [("ac", "Açık"), ("kapat", "Kapalı")])], baslat)

    await panel(ctx, "Pass Devir", icerik, ["d_kanal", "d_roller", "d_acik"], form, "Sistem Durumu", "durum")

# ---------- 5) Oto onay ----------
@bot.command(name="oto-onay")
async def oto_onay(ctx):
    def icerik():
        return ("Bulunduğunuz kanaldaki takım mesajlarını sıralayıp ilk sıralardaki takımlara onay tepkisi "
                f"basmanızı sağlar.\n- {E['sira']} Kanaldaki takım mesajları seçtiğiniz sıralamaya göre dizilir.\n"
                f"- {E['onay']} En üstteki takımdan başlanarak belirlediğiniz sayıda takıma onay tepkisi basılır.\n"
                f"- {E['red']} Geri kalan takımlara herhangi bir işlem uygulanmaz.",
                [("sira", "Sıralama", secenek(ayar("o_sira", "rastgele")),
                  "Takım mesajlarının hangi sıraya göre dizileceğini belirler. Onay, bu sıralamada en üstteki "
                  "takımlardan başlanarak verilir."),
                 ("sayi", "Onay Verilecek Takım Sayısı", f"{ayar('o_sayi', 20)} Takıma Onay Ver",
                  "Kaç takıma onay verileceğini belirler."),
                 ("gulen", "Onay Emojisi", ayar("o_emoji") or "✅",
                  "Onaylanan takımların mesajlarına basılacak tepki emojisidir. Boş bırakırsanız varsayılan "
                  "tepki kullanılır.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, sira, sayi, emoji):
        if not sayi.strip().isdigit() or not 1 <= int(sayi) <= 100:
            return "Takım sayısı 1 ile 100 arasında olmalı."
        emoji = emoji.strip() or "✅"
        liste = (await sirali(i.channel, sira))[:int(sayi)]
        try:
            for m in liste:
                await m.add_reaction(emoji)
        except discord.HTTPException:
            return "Tepki eklenemedi, emojiyi ve izinleri kontrol et."
        D["ayar"].update(o_sira=sira, o_sayi=int(sayi), o_emoji=emoji)
        kaydet()
        return f"{E['onay']} {len(liste)} takım onaylandı."

    form = lambda: Form("Otomatik Onay Ver", [
        secim_alani("Sıralama", SIRALAMA, ayar("o_sira", "rastgele")),
        yazi_alani("Takım Sayısı", "20"),
        yazi_alani("Onay Emojisi (Opsiyonel)", "✅", False),
    ], baslat)
    await panel(ctx, "Otomatik Onay", icerik, ["o_sira", "o_sayi", "o_emoji"], form)

# ---------- 6) Oto slot ----------
@bot.command(name="oto-slot")
async def oto_slot(ctx):
    tagler = [("evet", "Takım taglarını takımın yanına yaz"), ("hayir", "Takım taglarını yazma")]
    hedefler = [("kanal", "Bu Kanala İlet"), ("dm", "DM Yoluyla İlet")]

    def icerik():
        tag = f"{E['onay']} Yazılıyor" if ayar("s_tag") == "evet" else f"{E['red']} Yazılmıyor"
        hedef = f"{E['dm']} DM Yoluyla İlet" if ayar("s_hedef") == "dm" else f"{E['gonder']} Bu Kanala İlet"
        return ("Bulunduğunuz kanaldaki takımları sıralayıp bir slot listesi oluşturmanızı sağlar.\n"
                f"- {E['sira']} Kanaldaki takım mesajları seçtiğiniz sıralamaya göre dizilir.\n"
                f"- {E['sayi']} Her takım listeye bu sırayla, ayrı bir satır olarak yazılır.\n"
                f"- {E['gonder']} Hazırlanan liste, seçtiğiniz yönteme göre kanala gönderilir ya da size özel "
                "mesajla iletilir.",
                [("sira", "Sıralama", secenek(ayar("s_sira", "eski")),
                  "Takım mesajlarının hangi sıraya göre dizileceğini belirler. Takımlar slot listesine de bu "
                  "sırayla yazılır."),
                 ("tag", "Takım Tagları", tag,
                  "Takımın tagı varsa slot satırında takım isminin yanına yazılır. Kapalıyken listede yalnızca "
                  "takım isimleri görünür."),
                 ("yol", "Listenin İletilme Şekli", hedef,
                  "Slot listesinin nasıl iletileceğini belirler. Kanala gönderildiğinde listeyi herkes "
                  "görebilir, özelden iletildiğinde liste yalnızca size ulaşır.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, sira, tag, hedef):
        D["ayar"].update(s_sira=sira, s_tag=tag, s_hedef=hedef)
        kaydet()
        satirlar = []
        for n, m in enumerate(await sirali(i.channel, sira), 1):
            ad, _, t = takim_adi(m).partition("|")  # "Takım Adı | TAG"
            ek = f" [{t.strip()}]" if tag == "evet" and t.strip() else ""
            satirlar.append(f"**{n}.** {discord.utils.escape_markdown(ad.strip())}{ek}")
        try:
            await satirlari_gonder(i.user if hedef == "dm" else i.channel, "Slot Listesi", satirlar)
        except discord.Forbidden:
            return "Liste gönderilemedi, DM'lerin kapalı olabilir."

    form = lambda: Form("Otomatik Slot At", [
        secim_alani("Otomatik Slot Atma Filtresi", SIRALAMA, ayar("s_sira"), "Takımlar neye göre sıralansın."),
        radyo_alani("Takım Tagları", tagler, ayar("s_tag"), "Takım tagı takım isminin yanına yazılsın mı."),
        radyo_alani("Liste Nereye Gitsin", hedefler, ayar("s_hedef"), "Slot listesi nereye gitsin."),
    ], baslat)
    await panel(ctx, "Otomatik Slot Atma", icerik, ["s_sira", "s_tag", "s_hedef"], form)

# ---------- 7) Oto free ----------
@bot.command(name="oto-free-yaz")
async def oto_free(ctx):
    def icerik():
        return ("Bulunduğunuz kanaldaki takım isimlerini seçtiğiniz kanala free olarak yazmanızı sağlar.\n"
                f"- {E['gonder']} Kanaldaki her takım mesajı için ayrı bir mesaj gönderilir.\n"
                f"- {E['tag']} Takımın tagı varsa takım isminin altına eklenir.",
                [("kanal", "Freelerin Yazılacağı Kanal", goster("f_kanal", "kanal"),
                  "Free mesajlarının gönderileceği kanaldır.")],
                f"Kanalı aşağıdaki menüden seçtikten sonra {E['baslat']} **İşlemi Başlat** butonuna basmanız gerekir.")

    async def baslat(i):
        kanal = i.guild.get_channel(ayar("f_kanal", 0))
        if not kanal or not (sahip(i.user.id) or kanal.permissions_for(i.user).send_messages):
            return "Kanal bulunamadı veya o kanala yazma iznin yok."
        liste = await takim_mesajlari(i.channel)
        try:
            for m in liste:
                ad, _, t = takim_adi(m).partition("|")
                await kanal.send(f"{ad.strip()}\n{t.strip()}".strip())
        except discord.HTTPException:
            return "Mesaj gönderilemedi, botun izinlerini kontrol et."
        return f"{E['onay']} {len(liste)} takım {kanal.mention} kanalına yazıldı."

    await panel(ctx, "Otomatik Free Yazma", icerik, ["f_kanal"], baslat=baslat, gerekli="f_kanal",
                menu=lambda: ("f_kanal", ui.ChannelSelect(placeholder="Freelerin Yazılacağı Kanal",
                                                          channel_types=[discord.ChannelType.text])))

# ---------- 8) Takım sil ----------
@bot.command(name="takim-sil")
async def takim_sil(ctx):
    filtreler = {"tepkisiz": "Mesajında tepki olmayan takımlar", "passsiz": "Pass rolü olmayan takımlar"}

    def icerik():
        return ("Bulunduğunuz kanaldaki takım mesajlarından belirlediğiniz koşula uyanları toplu şekilde "
                f"silmenizi sağlar.\n- {E['gulen']} Mesajına hiç tepki gelmemiş takımları silebilirsiniz.\n"
                f"- {E['rol']} Ya da belirlediğiniz pass rolüne sahip olmayan takımları silebilirsiniz.",
                [("sira", "Hangi Takımlar Silinecek", filtreler[ayar("t_filtre", "tepkisiz")],
                  "Silinecek takımların hangi koşula göre seçileceğini belirler."),
                 ("rol", "Pass Rolü", goster("t_rol", "rol"),
                  "Pass rolü olmayan takımları silerken kullanılır. Diğer seçenekte bu ayar dikkate alınmaz.")],
                f"{E['baslat']} **İşlemi Başlat** butonuna bastığınızda ayar formu açılır. Silinen mesajlar geri "
                "getirilemez, bu yüzden işlemi başlatmadan önce ayarlarınızı kontrol etmeniz önerilir.")

    async def baslat(i, filtre, rol):
        if filtre == "passsiz" and not rol:
            return "Bu filtre için pass rolü seçmelisin."
        D["ayar"]["t_filtre"] = filtre
        if rol:
            D["ayar"]["t_rol"] = rol.id
        kaydet()
        sayi = 0
        for m in await takim_mesajlari(i.channel):
            if filtre == "tepkisiz":
                sil = not m.reactions
            else:
                kisiler = [i.guild.get_member(u.id) for u in [m.author, *m.mentions]]
                sil = not any(k and k.get_role(rol.id) for k in kisiler)
            if sil:
                try:
                    await m.delete()
                    sayi += 1
                except discord.HTTPException:
                    pass
        return f"{E['onay']} {sayi} mesaj silindi."

    def form():
        rol = ui.Label(text="Pass Rolü (Opsiyonel)",
                       description="Yalnızca \"Pass rolü olmayan takımlar\" seçiliyken gerekli.",
                       component=ui.RoleSelect(required=False, min_values=0))
        return Form("Takımları Sil", [radyo_alani("Takım Silme Filtresi", list(filtreler.items()),
                    ayar("t_filtre"), "Hangi takımlar silinsin."), rol], baslat)

    await panel(ctx, "Takım Silme", icerik, ["t_filtre", "t_rol"], form)

# ---------- 9-10) Oto rol ----------
@bot.command(name="scrim-oto-rol")
async def scrim_oto_rol(ctx):
    def icerik():
        return ("Butona basıp takım adını yazan kullanıcılara rol verir.",
                [("kanal", "Mesaj Kanalı", goster("so_kanal", "kanal"), "Butonlu mesajın gönderileceği kanaldır."),
                 ("rol", "Verilecek Rol", goster("so_rol", "rol"), "Takım adını yazan kullanıcıya verilir.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, kanal, rol, metin):
        kanal, rol = i.guild.get_channel(kanal.id), i.guild.get_role(rol.id)
        if hata := rol_uygun(rol, i.user):
            return hata
        D["ayar"].update(so_kanal=kanal.id, so_rol=rol.id, so_metin=metin)
        msg = await kanal.send(embed=embed("Takım Kaydı", metin, "rol"), view=OtoRolButonu())
        D["otorol"][str(msg.id)] = rol.id
        kaydet()

    form = lambda: Form("Takım Kaydı Kurulumu", [kanal_alani("Mesaj Kanalı"), rol_alani("Verilecek Rol"),
        uzun_alani("Mesaj", ayar("so_metin", "Butona basıp takım adını yaz, rolünü al."))], baslat)
    await panel(ctx, "Scrim Oto Rol", icerik, ["so_kanal", "so_rol", "so_metin"], form)

@bot.command(name="scrim-oto-rol-mesaj")
async def scrim_oto_rol_mesaj(ctx):
    def icerik():
        return ("Seçtiğiniz kanala mesaj yazan herkese otomatik rol verir.",
                [("kanal", "Takip Edilecek Kanal", goster("m_kanal", "kanal"), "Bu kanala yazanlar rol alır."),
                 ("rol", "Verilecek Rol", goster("m_rol", "rol"), "Yazan kullanıcıya verilir.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, kanal, rol):
        rol = i.guild.get_role(rol.id)
        if hata := rol_uygun(rol, i.user):
            return hata
        D["ayar"].update(m_kanal=kanal.id, m_rol=rol.id)
        kaydet()

    form = lambda: Form("Mesajla Oto Rol", [kanal_alani("Takip Edilecek Kanal"), rol_alani("Verilecek Rol")], baslat)
    await panel(ctx, "Scrim Oto Rol Mesaj", icerik, ["m_kanal", "m_rol"], form)

# ---------- 11-12) Emojili vote ----------
@bot.command(name="emoji-vote-kur")
async def vote_kur(ctx):
    def icerik():
        liste = "\n".join(f"<#{k}> {v}" for k, v in D["vote"].items()) or "Yok"
        return ("Seçtiğiniz kanaldaki mesajlara oylama emojisi ekler.",
                [("gulen", "Açık Oylamalar", liste[:800], "Emoji alanını boş bırakırsanız oylama kapanır.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, kanal, emoji):
        emoji = emoji.strip()
        if not emoji:
            D["vote"].pop(str(kanal.id), None)
        else:
            try:
                await i.message.add_reaction(emoji)
            except discord.HTTPException:
                return "Bu emojiyi kullanamıyorum."
            D["vote"][str(kanal.id)] = emoji
        kaydet()

    form = lambda: Form("Emojili Vote", [kanal_alani("Oylama Kanalı"), yazi_alani("Emoji", "👍", False)], baslat)
    await panel(ctx, "Emojili Vote", icerik, [], form)

@bot.command(name="emoji-vote-siralama")
async def vote_siralama(ctx, kanal: discord.TextChannel = None):
    kanal = kanal or ctx.channel
    emoji = D["vote"].get(str(kanal.id))
    if not emoji or not (sahip(ctx.author.id) or kanal.permissions_for(ctx.author).view_channel):
        return await ctx.send("Bu kanalda oylama yok veya kanalı göremiyorsun.")
    sonuc = []
    async for m in kanal.history(limit=500):
        for r in m.reactions:
            if str(r.emoji) == emoji and takim_adi(m):
                sonuc.append((r.count - r.me, takim_adi(m)))
    sonuc.sort(key=lambda x: x[0], reverse=True)
    await satirlari_gonder(ctx, "Vote Sıralaması",
        [f"**{n}.** {discord.utils.escape_markdown(ad)}: {oy} oy" for n, (oy, ad) in enumerate(sonuc[:50], 1)])

# ---------- 13-14) Takım cezası ----------
@bot.command(name="takim-cezasi")
async def takim_cezasi(ctx, *, metin: str = ""):
    if not metin:
        async def ayarla(i, rol, kanal):
            rol = i.guild.get_role(rol.id)
            if hata := rol_uygun(rol, i.user):
                return hata
            D["ayar"].update(z_rol=rol.id, z_kanal=kanal.id)
            kaydet()

        def icerik():
            return ("Takım cezalarında verilecek rolü ve duyuru kanalını ayarlar.",
                    [("rol", "Ceza Rolü", goster("z_rol", "rol"), "Cezalı kullanıcılara verilir."),
                     ("kanal", "Duyuru Kanalı", goster("z_kanal", "kanal"), "Cezalar burada duyurulur.")],
                    f"Kullanım: `{PREFIX}takim-cezasi @oyuncu @oyuncu + Takım + 3g + Sebep`")

        form = lambda: Form("Ceza Ayarları", [rol_alani("Ceza rolü"), kanal_alani("Duyuru kanalı")], ayarla)
        return await panel(ctx, "Takım Cezası Ayarları", icerik, ["z_rol", "z_kanal"], form)

    parcalar = [p.strip() for p in metin.split("+", 3)]
    rol = ctx.guild.get_role(ayar("z_rol", 0))
    uyeler = [m for m in ctx.message.mentions if isinstance(m, discord.Member) and not m.bot]
    if not rol:
        return await ctx.send(f"Önce `{PREFIX}takim-cezasi` ile ayarları yap.")
    saniye = sure_coz(parcalar[2]) if len(parcalar) == 4 else None
    if not saniye or not uyeler:
        return await ctx.send(f"Örnek: `{PREFIX}takim-cezasi @oyuncu + Takım + 3g + Sebep`")
    if hata := rol_uygun(rol, ctx.author):
        return await ctx.send(hata)
    cezali = [m.id for m in uyeler if await rol_islem(m, rol)]
    if not cezali:
        return await ctx.send("Rol kimseye verilemedi.")
    bitis = int(time.time()) + saniye
    D["cezalar"].append({"uyeler": cezali, "takim": parcalar[1][:80], "bitis": bitis,
                         "sebep": parcalar[3][:500], "rol": rol.id})
    kaydet()
    e = embed("Takım Cezası",
        f"**Takım:** {parcalar[1][:80]}\n{E['uye']} {' '.join(f'<@{u}>' for u in cezali)}\n"
        f"{E['tarih']} Bitiş: <t:{bitis}:F>\n{E['sebep']} Sebep: {parcalar[3][:500]}", "ceza")
    await gonder(ayar("z_kanal"), embed=e)
    await ctx.send(embed=e)

@bot.command(name="cezali-takimlar")
async def cezali_takimlar(ctx):
    await satirlari_gonder(ctx, "Cezalı Takımlar",
        [f"{E['ceza']} **{c['takim']}**: <t:{c['bitis']}:R> ({c['sebep'][:100]})" for c in D["cezalar"]])

# ================= YARDIM MENÜSÜ =================
KATEGORILER = [
    ("ceza", "Koruma", "Kullanıcıları yasaklama ve sunucudan atma komutları", [
        ("ban @üye [sebep]", "Üyeleri Yasakla"), ("kick @üye [sebep]", "Üyeleri At"),
        ("unban ID", "Üyeleri Yasakla")]),
    ("bilgi", "Genel", "Kullanıcı, sunucu ve rol bilgi panelleri ile yardım menüsü", [
        (x, "Herkes") for x in ("yardım", "ping", "kullanici [@üye]", "avatar [@üye]", "banner [@üye]",
        "kullanici-rolleri [@üye]", "izinler [@üye]", "sunucu", "kurucu", "kanallar", "roller",
        "rol-bilgi @rol", "emojiler [disa]", "sunucu-profil")] + [("yasaklilar", "Üyeleri Yasakla")]),
    ("yetkili", "Moderasyon", "Rol, mesaj, kanal ve kullanıcı işlemleri", [
        ("embed metin", "Mesajları Yönet"), ("yaz metin", "Mesajları Yönet"),
        ("sil 50 [@üye]", "Mesajları Yönet"), ("snipe", "Mesajları Yönet veya izinli rol"),
        ("snipe-izin @rol", "Yönetici"), ("rol-ver @üye @rol...", "Rolleri Yönet"),
        ("rol-al @üye @rol...", "Rolleri Yönet"), ("herkese-rol-ver @rol...", "Yönetici"),
        ("herkesten-rol-al @rol...", "Yönetici"), ("sureli-rol @üye @rol 1g", "Rolleri Yönet"),
        ("sureli-roller", "Rolleri Yönet"), ("isim @üye yeni ad", "Takma Adları Yönet"),
        ("zaman-asimi @üye 10dk [sebep]", "Üyelere Zaman Aşımı"),
        ("zaman-asimi-kaldir @üye", "Üyelere Zaman Aşımı"), ("ses-cek [@üye]", "Üyeleri Taşı"),
        ("afk [sebep]", "Herkes"), ("kilitle [#kanal] [sebep]", "Kanalları Yönet"),
        ("kilit-ac [#kanal] [sebep]", "Kanalları Yönet"), ("yavas-mod saniye", "Kanalları Yönet"),
        ("emoji-ekle ad [emoji veya görsel]", "Emojileri Yönet")]),
    ("baslik", "Scrim Komutları", "Turnuva ve scrim iş akışı: confirm, slot, pass ve vote sistemleri", [
        (x, "Scrim yetkilisi") for x in ("scrim-rol", "confirm", "oto-pass", "pass-devir", "oto-onay",
        "oto-slot", "oto-free-yaz", "takim-sil", "scrim-oto-rol", "scrim-oto-rol-mesaj",
        "emoji-vote-kur", "emoji-vote-siralama [#kanal]", "takim-cezasi", "cezali-takimlar")]),
]
SCRIM_KOMUTLARI = {x.split()[0] for x, _ in KATEGORILER[-1][3]}

# komut|Türkçe açıklama|English description|örnek kullanım
_ACIKLAMA = """koruma|Koruma merkezini açar|Opens the protection center|
koruma-izin|Üye veya rolü korumalardan muaf tutar|Exempts a member or role|@Yetkili
yedek|Rol ve kanal yedeği alır, geri kurar|Backs up and restores roles and channels|al
ban|Kullanıcıyı yasaklar|Bans a user|@üye küfür
kick|Üyeyi sunucudan atar|Kicks a member|@üye spam
unban|Yasağı kaldırır|Removes a ban|123456789012345678
yardım|Komutları ve ayrıntılarını gösterir|Shows commands and details|oynat
ping|Botun gecikmesini gösterir|Shows latency|
kullanici|Hesap ve sunucu bilgisi kartı|User info card|@üye
avatar|Avatarı gösterir|Shows the avatar|@üye
banner|Bannerı gösterir|Shows the banner|@üye
kullanici-rolleri|Üyenin rollerini listeler|Lists a member's roles|@üye
izinler|Üyenin izinlerini listeler|Lists a member's permissions|@üye
sunucu|Sunucu bilgisi kartı|Server info card|
kurucu|Sunucu sahibini gösterir|Shows the owner|
kanallar|Kanal sayıları ve özel kanallar|Channel overview|
roller|Rolleri listeler|Lists roles|
rol-bilgi|Bir rolün ayrıntıları|Role details|@rol
emojiler|Emojileri listeler veya zip yapar|Lists or exports emojis|disa
sunucu-profil|Sunucu ikonu ve bannerı|Server icon and banner|
yasaklilar|Yasaklı kullanıcıları listeler|Lists banned users|
embed|Metni embed olarak gönderir|Sends text as an embed|Scrim 21.00'de
yaz|Metni bot adıyla gönderir|Sends text as the bot|Merhaba
sil|Mesajları siler|Deletes messages|50 @üye
snipe|Son silinen mesajı gösterir|Shows the last deleted message|
snipe-izin|Snipe kullanabilecek rolü seçer|Sets the snipe role|@rol
rol-ver|Üyeye rol verir|Gives roles|@üye @rol
rol-al|Üyeden rol alır|Removes roles|@üye @rol
herkese-rol-ver|Herkese rol verir|Gives a role to everyone|@rol
herkesten-rol-al|Herkesten rol alır|Removes a role from everyone|@rol
sureli-rol|Süreli rol verir|Gives a timed role|@üye @rol 1g
sureli-roller|Süreli rolleri listeler|Lists timed roles|
isim|Takma adı değiştirir|Changes a nickname|@üye Yeni Ad
zaman-asimi|Üyeyi susturur|Times a member out|@üye 10dk flood
zaman-asimi-kaldir|Susturmayı kaldırır|Removes a timeout|@üye
ses-cek|Üyeleri ses kanalına çeker|Moves members to your voice channel|@üye
afk|AFK olduğunuzu işaretler|Marks you as AFK|yemekteyim
kilitle|Kanalı mesaja kapatır|Locks a channel|#genel bakım
kilit-ac|Kanal kilidini açar|Unlocks a channel|#genel
yavas-mod|Yavaş mod ayarlar|Sets slow mode|5
emoji-ekle|Sunucuya emoji ekler|Adds an emoji|ad :emoji:
basvuru-sistemi|Başvuru mesajını kurar|Sets up applications|
basvuru-sorular|Başvuru sorularını değiştirir|Edits application questions|
oynat|Şarkı çalar veya kuyruğa ekler|Plays or queues a song|Sezen Aksu Gülümse
duraklat|Müziği duraklatır|Pauses music|
devam|Müziği sürdürür|Resumes music|
atla|Sıradaki şarkıya geçer|Skips the song|
durdur|Müziği kapatır|Stops music|
kuyruk|Kuyruğu gösterir|Shows the queue|
cikar|Kuyruktan şarkı çıkarır|Removes a queued song|2
ses|Ses düzeyini ayarlar|Sets the volume|60
filtre|Ses filtresi uygular|Applies an audio filter|nightcore
dil|Bot dilini seçer (tr/en)|Sets the language (tr/en)|en
scrim-kurulum|Scrim rol ve kanallarını kurar|Creates scrim role and channels|
slotlar|Slot listesi görseli|Slot list image|
mac|Maç sonucunu elle girer|Enters a match manually|1 3 1 7
sonuclar|Sonuç tablosu görseli|Standings image|1
puan-sistemi|Puan sistemini seçer veya özelleştirir|Selects the point system|
tablo-temizle|Takım ve maçları siler|Clears teams and matches|onayla
oto-logo-yukle|Kanaldaki logoları tarar|Scans logos in the channel|
optik-ayarlari|Optik okuma modunu seçer|Sets the OCR mode|
optik-test|OCR motorunu dener|Tests the OCR engine|
kayit-ac|Butonla slot alımı açar|Opens slot registration|
logo-kontrol|Takımın logosunu gösterir|Shows a team logo|Nova
logo-sil|Takım logosunu siler|Deletes a team logo|Nova
logo-kirpma|Logo kırpma modunu seçer|Sets logo cropping|
varsayilan-logo|Logosuz takımlara logo|Default team logo|
mvp|En çok kill alanları gösterir|Top fraggers|1
log-sistemi|Log kanallarını kurar, açıp kapatır|Sets up logging|
destek-sistemi|Destek mesajını kurar|Sets up tickets|
destek-karaliste|Kullanıcının talep açmasını engeller|Blocks a user from tickets|@üye
tablo-ayarlari|Tablo yazı ve rengini ayarlar|Table font and color|
destek-tatil|Destek tatil modu|Ticket vacation mode|
sa-as|Selama otomatik cevap|Greeting auto reply|
oto-rol|Yeni üyelere rol|Role for new members|
oto-mesaj|Hazır cevaplar|Auto responses|
buton-rol|Butonla rol mesajı|Button roles|
tag-rol|Sunucu etiketine rol|Role for server tag|
giris-cikis|Karşılama ve ayrılma mesajı|Join and leave messages|
tasarim-ayarlari|Renk, saat dilimi ve imza|Color, timezone and footer|
destek-ayarlari|Talep türleri, saat ve otomasyon|Ticket types and automation|
destek-yetki|Yetkili rollerine ayrı izin|Per-role ticket permissions|
destek-sorular|Türe özel sorular|Questions per ticket type|
destek-istatistik|Destek istatistikleri|Ticket statistics|
dm-duyuru|Role özel mesaj duyurusu|DM announcement|
dm-kapat|DM duyurularını kapatır|Opts out of announcements|
confirm|Katılım yoklaması açar|Opens an attendance check|
scrim-rol|Scrim yetkili rolünü seçer|Sets the scrim staff role|
oto-pass|Takımlara toplu pass|Bulk pass role|
pass-devir|Pass devir sistemi|Pass transfer|
oto-onay|İlk takımlara onay tepkisi|Approves first teams|
oto-slot|Kanaldan slot listesi|Builds a slot list|
oto-free-yaz|Takımları free yazar|Posts teams as free|
takim-sil|Filtreli takım silme|Deletes team messages|
scrim-oto-rol|Butonla takım rolü|Team role button|
scrim-oto-rol-mesaj|Yazana otomatik rol|Role on message|
emoji-vote-kur|Emojili oylama kurar|Sets up emoji voting|
emoji-vote-siralama|Oylama sıralaması|Voting ranking|#kanal
takim-cezasi|Süreli takım cezası|Timed team penalty|@oyuncu + Nova + 3g + sebep
cezali-takimlar|Süren cezaları listeler|Lists penalties|"""
ACIKLAMA = {p[0]: p[1:] for p in (x.split("|") for x in _ACIKLAMA.splitlines())}
EN_KATEGORI = {"Koruma": "Protection", "Genel": "General", "Moderasyon": "Moderation", "Başvuru": "Applications",
               "Müzik": "Music", "Scrim Sistemi": "Scrim System", "Log ve Destek": "Logs & Tickets",
               "Sistemler": "Systems", "Scrim Komutları": "Scrim Commands", "DM Duyuru": "DM Announcements",
               "Ek Ayarlar": "Extra Settings"}
SAYFA_BOYU = 5

def komut_bilgisi(ad):
    a = ACIKLAMA.get(ad)
    return (T(a[0], a[1]), a[2]) if a else ("", "")

class YardimMenu(ui.LayoutView):
    """Ana menü → kategori (5'er komut) → komut ayrıntısı."""
    def __init__(self, guild, sahip_id, kategori=None, komut=None):
        super().__init__(timeout=600)
        self.guild, self.sahip, self.kategori, self.komut, self.sayfa = guild, sahip_id, kategori, komut, 0
        self.ciz()

    def git(self, kategori, sayfa=0, komut=None):
        async def fn(i):
            if i.user.id != self.sahip:
                return await i.response.send_message(T("Kendi menün için /yardım yaz.", "Use /yardım for your own menu."), ephemeral=True)
            self.kategori, self.sayfa, self.komut = kategori, max(0, sayfa), komut
            self.ciz()
            await i.response.edit_message(view=self)
        return fn

    def ciz(self):
        self.clear_items()
        if self.kategori is None:
            parca = [ui.TextDisplay(f"## {E['baslik']} {self.guild.name} {T('Yardım Menüsü', 'Help Menu')}\n"
                     + T("Bir kategori seç. Her komutun ne yaptığı, kullanımı, örneği ve gereken izin yazar.",
                         "Pick a category. Each command shows what it does, usage, an example and permission.")), ui.Separator()]
            satir = "\n".join(f"{E[k[0]]} **{T(k[1], EN_KATEGORI.get(k[1], k[1]))}** `{len(k[3])}`" for k in KATEGORILER)
            menu = ui.Select(placeholder=T("Kategori seç", "Choose a category"), options=[
                discord.SelectOption(label=T(k[1], EN_KATEGORI.get(k[1], k[1])), value=str(n)) for n, k in enumerate(KATEGORILER)])

            async def sec(i):
                await self.git(int(menu.values[0]))(i)

            menu.callback = sec
            parca += [ui.TextDisplay(satir), ui.ActionRow(menu)]
        else:
            ikon, ad, _, liste = KATEGORILER[self.kategori]
            baslik = f"## {E[ikon]} {T(ad, EN_KATEGORI.get(ad, ad))}"
            geri = buton(T("Ana Menü", "Home"), "bilgi", self.git(None))
            if self.komut:
                kullanim, gerekli = next(x for x in liste if x[0].split()[0] == self.komut)
                on = "/" if self.komut in SLASH_SISTEMLER else PREFIX
                aciklama, ornek = komut_bilgisi(self.komut)
                parca = [ui.TextDisplay(f"{baslik}\n### `{on}{self.komut}`\n{aciklama}\n\n"
                    f"**{T('Kullanım', 'Usage')}:** `{on}{kullanim}`\n**{T('Örnek', 'Example')}:** `{on}{self.komut}"
                    f"{' ' + ornek if ornek else ''}`\n**{T('Gereken izin', 'Permission')}:** {gerekli}"),
                    ui.ActionRow(buton(T("Listeye Dön", "Back"), "geri", self.git(self.kategori, self.sayfa)), geri)]
            else:
                toplam = (len(liste) - 1) // SAYFA_BOYU + 1
                dilim = liste[self.sayfa * SAYFA_BOYU:(self.sayfa + 1) * SAYFA_BOYU]
                parca = [ui.TextDisplay(baslik)]
                for k, gerekli in dilim:
                    ad_k = k.split()[0]
                    on = "/" if ad_k in SLASH_SISTEMLER else PREFIX
                    parca += [ui.Separator(), ui.TextDisplay(f"**`{on}{k}`**\n{komut_bilgisi(ad_k)[0]}\n-# {T('İzin', 'Permission')}: {gerekli}")]
                menu = ui.Select(placeholder=T("Ayrıntı için komut seç", "Select a command for details"),
                                 options=[discord.SelectOption(label=x[0].split()[0]) for x in dilim])

                async def detay(i):
                    await self.git(self.kategori, self.sayfa, menu.values[0])(i)

                menu.callback = detay
                parca += [ui.Separator(), ui.TextDisplay(f"-# {self.sayfa + 1}/{toplam}"), ui.ActionRow(menu), ui.ActionRow(
                    buton(T("Önceki", "Previous"), "geri", self.git(self.kategori, self.sayfa - 1), disabled=self.sayfa == 0),
                    buton(T("Sonraki", "Next"), "ileri", self.git(self.kategori, self.sayfa + 1), disabled=self.sayfa >= toplam - 1),
                    geri)]
        self.add_item(ui.Container(*parca, accent_colour=MAVI))

@bot.command(name="yardım", aliases=["yardim", "help"])
async def k_yardim(ctx, *, ara: str = ""):
    ara = anahtar(ara.lstrip("!/")) if ara else ""
    for n, (_, ad, _, liste) in enumerate(KATEGORILER):
        for sira, (k, _) in enumerate(liste):
            if ara and anahtar(k.split()[0]) == ara:
                view = YardimMenu(ctx.guild, ctx.author.id, n, k.split()[0])
                view.sayfa = sira // SAYFA_BOYU
                return await ctx.send(view=view)
    secili = next((n for n, k in enumerate(KATEGORILER) if ara and (anahtar(k[1]).startswith(ara)
                   or anahtar(EN_KATEGORI.get(k[1], "")).startswith(ara))), None)
    await ctx.send(view=YardimMenu(ctx.guild, ctx.author.id, secili))

def sunucu_karti(guild, metin, renk=None):
    resim = sunucu_resmi(guild)
    e = discord.Embed(description=metin[:4096], color=renk or MAVI, timestamp=discord.utils.utcnow())
    e.set_author(name=guild.name, icon_url=resim)
    e.set_thumbnail(url=resim)
    e.set_footer(text=ALT_YAZI, icon_url=bot.user.display_avatar.url)
    return e

async def bildir(ctx, metin, baslik=None, ikon="bilgi", resim=None, renk=None):
    bas = f"{E[ikon]} **{baslik}**\n" if baslik else ""
    e = sunucu_karti(ctx.guild, bas + metin, renk)
    if resim:
        e.set_thumbnail(url=resim)
    await ctx.send(embed=e)

def hedef_hatasi(ctx, uye):
    """Kendinden veya bottan yüksek birine işlem yapılmasını engeller."""
    if uye == ctx.author or uye == ctx.guild.me or uye.id == ctx.guild.owner_id:
        return "Bu kullanıcıya işlem uygulanamaz."
    if ctx.author.id != ctx.guild.owner_id and not sahip(ctx.author.id) and uye.top_role >= ctx.author.top_role:
        return "Bu kullanıcının rolü seninkiyle aynı veya daha yüksek."
    if uye.top_role >= ctx.guild.me.top_role:
        return "Bot rolü bu kullanıcının rolünden yukarıda olmalı."

# ================= KORUMA =================
@bot.command(name="ban")
@izin(ban_members=True)
async def k_ban(ctx, kullanici: discord.User, *, sebep: str = "Belirtilmedi"):
    uye = ctx.guild.get_member(kullanici.id)
    if uye and (hata := hedef_hatasi(ctx, uye)):
        return await bildir(ctx, hata, "Ban", "red")
    await ctx.guild.ban(kullanici, reason=f"{ctx.author}: {sebep}"[:500], delete_message_seconds=0)
    await bildir(ctx, f"{kullanici.mention} yasaklandı.\nSebep: {sebep}", "Ban", "ceza")

@bot.command(name="kick")
@izin(kick_members=True)
async def k_kick(ctx, uye: discord.Member, *, sebep: str = "Belirtilmedi"):
    if hata := hedef_hatasi(ctx, uye):
        return await bildir(ctx, hata, "Kick", "red")
    await uye.kick(reason=f"{ctx.author}: {sebep}"[:500])
    await bildir(ctx, f"{uye.mention} sunucudan atıldı.\nSebep: {sebep}", "Kick", "ceza")

@bot.command(name="unban")
@izin(ban_members=True)
async def k_unban(ctx, kullanici_id: int):
    await ctx.guild.unban(discord.Object(kullanici_id), reason=str(ctx.author))
    await bildir(ctx, f"<@{kullanici_id}> kullanıcısının yasağı kaldırıldı.", "Unban", "onay")

# ================= GENEL =================
def tarih(t):
    return f"<t:{int(t.timestamp())}:D> (<t:{int(t.timestamp())}:R>)"

def kisalt(liste):
    return (" ".join(liste) or "Yok")[:3800]

@bot.command(name="ping")
async def k_ping(ctx):
    bas = time.perf_counter()
    msg = await ctx.send("Ölçülüyor...")
    gidis = (time.perf_counter() - bas) * 1000
    await msg.edit(content=None, embed=embed("Ping", f"WebSocket: **{bot.latency * 1000:.0f} ms**\n"
                                             f"Gidiş dönüş: **{gidis:.0f} ms**", "durum"))

@bot.command(name="avatar")
async def k_avatar(ctx, uye: discord.Member = None):
    u = uye or ctx.author
    a = u.display_avatar
    e = embed(f"{u.display_name} Avatar", " • ".join(
        f"[{f.upper()}]({a.replace(format=f, size=1024).url})" for f in ("png", "jpg", "webp")), "uye")
    e.set_image(url=a.with_size(1024).url)
    await ctx.send(embed=e)

@bot.command(name="banner")
async def k_banner(ctx, kullanici: discord.User = None):
    u = await bot.fetch_user((kullanici or ctx.author).id)
    e = embed(f"{u.display_name} Banner", "" if u.banner else "Banner yok.", "uye")
    if u.banner:
        e.set_image(url=u.banner.with_size(1024).url)
    await ctx.send(embed=e)

@bot.command(name="kullanici-rolleri")
async def k_urol(ctx, uye: discord.Member = None):
    u = uye or ctx.author
    await bildir(ctx, kisalt([r.mention for r in reversed(u.roles[1:])]), f"{u.display_name} Rolleri", "rol")

@bot.command(name="izinler")
async def k_izin(ctx, uye: discord.Member = None):
    u = uye or ctx.author
    ad = ", ".join(TEHLIKELI[k] for k, v in u.guild_permissions if v and k in TEHLIKELI)
    diger = ", ".join(k.replace("_", " ") for k, v in u.guild_permissions if v and k not in TEHLIKELI)
    await bildir(ctx, f"**Yönetim izinleri:** {ad or 'Yok'}\n**Diğer:** {diger or 'Yok'}",
                 f"{u.display_name} İzinleri", "yetkili")

@bot.command(name="kurucu")
async def k_kurucu(ctx):
    u = await bot.fetch_user(ctx.guild.owner_id)
    await bildir(ctx, f"{u.mention}\n**Ad:** {u.name}\n**ID:** {u.id}\n**Hesap:** {tarih(u.created_at)}",
                 "Kurucu", "rol", u.display_avatar.url)

@bot.command(name="roller")
async def k_roller(ctx):
    await bildir(ctx, kisalt([r.mention for r in reversed(ctx.guild.roles[1:])]), "Roller", "rol")

@bot.command(name="rol-bilgi")
async def k_rolbilgi(ctx, *, rol: discord.Role):
    await bildir(ctx, f"{rol.mention}\n**ID:** {rol.id}\n**Renk:** {rol.colour}\n**Üye:** {len(rol.members)}\n"
                 f"**Sıra:** {rol.position}\n**Ayrı gösterilir:** {'Evet' if rol.hoist else 'Hayır'}\n"
                 f"**Oluşturulma:** {tarih(rol.created_at)}", "Rol Bilgi", "rol")

@bot.command(name="emojiler")
async def k_emojiler(ctx, secenek: str = ""):
    if secenek != "disa":
        return await bildir(ctx, kisalt([str(x) for x in ctx.guild.emojis[:80]])
                            + f"\n\nZip için: `{PREFIX}emojiler disa`", "Emojiler", "emoji")
    if not yetki(ctx.author).manage_emojis:
        return await ctx.send("Dışa aktarmak için Emojileri Yönet izni gerekir.")
    cikti = io.BytesIO()
    async with ctx.typing():
        with zipfile.ZipFile(cikti, "w") as z:
            for x in ctx.guild.emojis:
                z.writestr(f"{x.name}_{x.id}.{'gif' if x.animated else 'png'}", await x.read())
    if cikti.tell() > ctx.guild.filesize_limit:
        return await ctx.send("Zip dosyası yükleme sınırını aşıyor.")
    cikti.seek(0)
    await ctx.send(file=discord.File(cikti, "emojiler.zip"))

@bot.command(name="yasaklilar")
@izin(ban_members=True)
async def k_yasakli(ctx):
    satir = [f"{b.user} ({b.user.id}): {(b.reason or 'Sebep yok')[:80]}"
             async for b in ctx.guild.bans(limit=200)]
    await satirlari_gonder(ctx, "Yasaklılar", satir)

@bot.command(name="sunucu-profil")
async def k_profil(ctx):
    g = ctx.guild
    e = embed(g.name, "" if g.icon or g.banner else "İkon ve banner yok.", "bilgi")
    if g.icon:
        e.set_thumbnail(url=g.icon.url)
    if g.banner:
        e.set_image(url=g.banner.url)
    await ctx.send(embed=e)

# ================= MODERASYON =================
@bot.command(name="embed")
@izin(manage_messages=True)
async def k_embed(ctx, *, metin: str):
    await ctx.message.delete()
    await ctx.send(embed=discord.Embed(description=metin[:4096], color=MAVI))

@bot.command(name="yaz")
@izin(manage_messages=True)
async def k_yaz(ctx, *, metin: str):
    await ctx.message.delete()
    await ctx.send(metin[:2000])

@bot.command(name="sil")
@izin(manage_messages=True)
async def k_sil(ctx, sayi: commands.Range[int, 1, 500], uye: discord.Member = None):
    await ctx.message.delete()
    silinen = await ctx.channel.purge(limit=sayi, check=lambda m: not uye or m.author == uye)
    await ctx.send(f"{E['sil']} {len(silinen)} mesaj silindi.", delete_after=5)

SILINEN = {}

@bot.listen()
async def on_message_delete(m):
    if m.guild and m.guild.id == SUNUCU_ID and not m.author.bot:
        SILINEN[m.channel.id] = m

@bot.command(name="snipe")
async def k_snipe(ctx):
    izinli = any(r.id == ayar("snipe_rol") for r in ctx.author.roles)
    if not (izinli or sahip(ctx.author.id) or ctx.channel.permissions_for(ctx.author).manage_messages):
        return await ctx.send("Snipe kullanma iznin yok.")
    m = SILINEN.get(ctx.channel.id)
    if not m:
        return await ctx.send("Silinen mesaj yok.")
    await bildir(ctx, f"{m.author.mention}: {m.content[:3800] or '(yalnızca ek)'}", "Snipe", "sil")

@bot.command(name="snipe-izin")
@izin(administrator=True)
async def k_snipeizin(ctx, rol: discord.Role):
    D["ayar"]["snipe_rol"] = rol.id
    kaydet()
    await ctx.send(f"{E['onay']} {rol.mention} snipe kullanabilir.")

async def rol_toplu(ctx, uye, roller, ver):
    if not roller:
        return await ctx.send("En az bir rol etiketle.")
    if uye != ctx.author and (hata := hedef_hatasi(ctx, uye)):
        return await ctx.send(hata)
    for rol in roller:
        if hata := rol_uygun(rol, ctx.author):
            return await ctx.send(hata)
    basarili = [r.mention for r in roller if await rol_islem(uye, r, ver)]
    await bildir(ctx, f"{uye.mention} {' '.join(basarili) or 'hiçbir rol'} "
                 f"{'verildi' if ver else 'alındı'}.", "Rol", "rol")

@bot.command(name="rol-ver")
@izin(manage_roles=True)
async def k_rolver(ctx, uye: discord.Member, *roller: discord.Role):
    await rol_toplu(ctx, uye, roller, True)

@bot.command(name="rol-al")
@izin(manage_roles=True)
async def k_rolal(ctx, uye: discord.Member, *roller: discord.Role):
    await rol_toplu(ctx, uye, roller, False)

async def herkese(ctx, roller, ver):
    if not roller:
        return await ctx.send("En az bir rol etiketle.")
    for rol in roller:
        if hata := rol_uygun(rol, ctx.author):
            return await ctx.send(hata)
    await ctx.send("İşlem başladı, üye sayısına göre uzun sürebilir.")
    sayi = 0
    for uye in ctx.guild.members:
        for rol in roller:
            if not uye.bot and (rol in uye.roles) != ver:
                sayi += await rol_islem(uye, rol, ver)
    await ctx.send(f"{E['onay']} Bitti: {sayi} işlem yapıldı.")

@bot.command(name="herkese-rol-ver")
@izin(administrator=True)
async def k_herkesever(ctx, *roller: discord.Role):
    await herkese(ctx, roller, True)

@bot.command(name="herkesten-rol-al")
@izin(administrator=True)
async def k_herkesal(ctx, *roller: discord.Role):
    await herkese(ctx, roller, False)

@bot.command(name="sureli-rol")
@izin(manage_roles=True)
async def k_sureli(ctx, uye: discord.Member, rol: discord.Role, *, sure: str):
    saniye = sure_coz(sure)
    hata = rol_uygun(rol, ctx.author) or (uye != ctx.author and hedef_hatasi(ctx, uye))
    if not saniye or hata:
        return await ctx.send(hata or "Süre hatalı. Örnek: 1g")
    if not await rol_islem(uye, rol):
        return await ctx.send("Rol verilemedi.")
    bitis = int(time.time()) + saniye
    kayitlar = D["ayar"].setdefault("sureli", [])
    kayitlar[:] = [x for x in kayitlar if (x[0], x[1]) != (uye.id, rol.id)]
    kayitlar.append([uye.id, rol.id, bitis])
    kaydet()
    await bildir(ctx, f"{uye.mention} {rol.mention} aldı. Bitiş: <t:{bitis}:R>", "Süreli Rol", "sure")

@bot.command(name="sureli-roller")
@izin(manage_roles=True)
async def k_sureliler(ctx):
    await satirlari_gonder(ctx, "Süreli Roller",
                           [f"<@{u}> <@&{r}> <t:{b}:R>" for u, r, b in ayar("sureli", [])])

@tasks.loop(seconds=15)
@guvenli
async def sureli_kontrol():
    guild = bot.get_guild(SUNUCU_ID)
    for kayit in list(ayar("sureli", [])):
        if guild and kayit[2] <= time.time():
            uye, rol = guild.get_member(kayit[0]), guild.get_role(kayit[1])
            if uye and rol:
                await rol_islem(uye, rol, False)
            D["ayar"]["sureli"].remove(kayit)
            kaydet()

@bot.command(name="isim")
@izin(manage_nicknames=True)
async def k_isim(ctx, uye: discord.Member, *, ad: str):
    if uye != ctx.author and (hata := hedef_hatasi(ctx, uye)):
        return await ctx.send(hata)
    await uye.edit(nick=ad[:32])
    await ctx.send(f"{E['onay']} İsim değiştirildi.")

@bot.command(name="zaman-asimi")
@izin(moderate_members=True)
async def k_timeout(ctx, uye: discord.Member, sure: str, *, sebep: str = "Belirtilmedi"):
    saniye = sure_coz(sure)
    if not saniye or saniye > 28 * 86400:
        return await ctx.send("Süre hatalı (en fazla 28g). Örnek: 10dk")
    if hata := hedef_hatasi(ctx, uye):
        return await ctx.send(hata)
    await uye.timeout(datetime.timedelta(seconds=saniye), reason=f"{ctx.author}: {sebep}"[:500])
    await bildir(ctx, f"{uye.mention} susturuldu ({sure}).\nSebep: {sebep}", "Zaman Aşımı", "sure")

@bot.command(name="zaman-asimi-kaldir")
@izin(moderate_members=True)
async def k_untimeout(ctx, uye: discord.Member):
    if hata := hedef_hatasi(ctx, uye):
        return await ctx.send(hata)
    await uye.timeout(None, reason=str(ctx.author))
    await ctx.send(f"{E['onay']} Zaman aşımı kaldırıldı.")

@bot.command(name="ses-cek")
@izin(move_members=True)
async def k_sescek(ctx, uye: discord.Member = None):
    if not ctx.author.voice:
        return await ctx.send("Önce bir ses kanalına gir.")
    hedef = ctx.author.voice.channel
    kisiler = [uye] if uye else [m for k in ctx.guild.voice_channels for m in k.members]
    sayi = 0
    for m in kisiler:
        if m.voice and m.voice.channel != hedef and (sahip(ctx.author.id) or m.voice.channel.permissions_for(ctx.author).move_members):
            try:
                await m.move_to(hedef)
                sayi += 1
            except discord.HTTPException:
                pass
    await ctx.send(f"{E['onay']} {sayi} kişi çekildi.")

AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül",
         "Ekim", "Kasım", "Aralık")

def sure_yazi(saniye):
    parcalar = ((saniye // 86400, "gün"), (saniye % 86400 // 3600, "saat"),
                (saniye % 3600 // 60, "dakika"), (saniye % 60, "saniye"))
    return " ".join(f"{n} {ad}" for n, ad in parcalar if n) or "0 saniye"

def tarih_yazi(zaman):
    d = datetime.datetime.fromtimestamp(zaman, datetime.timezone.utc) + datetime.timedelta(hours=ayar("saat", 3))
    return f"{d.day} {AYLAR[d.month - 1]} {d.year} {d:%H:%M:%S}"

@bot.command(name="afk")
async def k_afk(ctx, *, sebep: str = "Belirtilmedi"):
    D["ayar"].setdefault("afk", {})[str(ctx.author.id)] = [sebep[:200], int(time.time())]
    kaydet()
    await ctx.send(embed=sunucu_karti(ctx.guild,
        f"{E['uyku']} {ctx.author.mention}, artık AFK olarak görünüyorsunuz. Sizi etiketleyenlere AFK olduğunuz "
        "bildirilir. Herhangi bir kanala ilk mesajınızı gönderdiğinizde AFK durumunuz kaldırılır."
        f"\n\n{E['kalem']} **Sebep:** {sebep[:200]}", 0x3B82F6))

async def afk_kontrol(msg):
    afk = D["ayar"].get("afk", {})
    if kayit := afk.pop(str(msg.author.id), None):
        kaydet()
        await msg.reply(mention_author=False, embed=sunucu_karti(msg.guild,
            f"{E['uyku']} {msg.author.mention}, tekrar hoş geldiniz. **{sure_yazi(int(time.time()) - kayit[1])}** "
            f"boyunca AFK'ydınız. AFK durumunuz kaldırıldı.\n\n{E['kalem']} **Sebep:** {kayit[0]}\n"
            f"{E['saat']} **AFK başlangıcı:** {tarih_yazi(kayit[1])}", 0x2ECC71))
    for u in msg.mentions[:3]:
        if u != msg.author and (k := afk.get(str(u.id))):
            await msg.reply(mention_author=False, delete_after=20, embed=sunucu_karti(msg.guild,
                f"{E['uyku']} {u.mention} şu anda AFK ({sure_yazi(int(time.time()) - k[1])}).\n\n"
                f"{E['kalem']} **Sebep:** {k[0]}", 0x3B82F6))

KILIT_IZINLERI = ("send_messages", "send_messages_in_threads")

async def kilit(ctx, kanal, kapat, sebep=""):
    if not (sahip(ctx.author.id) or kanal.permissions_for(ctx.author).manage_channels):
        return await ctx.send(f"{E['uyari']} O kanalı yönetme iznin yok.")
    g, kilitler = ctx.guild, D["ayar"].setdefault("kilit", {})
    anahtar_k, neden = str(kanal.id), f"{ctx.author}: {sebep}"[:500]
    if kapat:
        if anahtar_k in kilitler:
            return await ctx.send(f"{E['uyari']} Kanal zaten kilitli.")
        # @everyone + kanalda yazmasına açıkça izin verilmiş rol ve üyeler (bot hariç)
        hedefler = [g.default_role] + [t for t, o in kanal.overwrites.items()
                    if t.id != g.default_role.id and t.id != g.me.id and o.send_messages
                    and t not in g.me.roles]
        eski = kilitler[anahtar_k] = {}
        for t in hedefler:
            izin = kanal.overwrites_for(t)
            eski[str(t.id)] = [getattr(izin, p) for p in KILIT_IZINLERI]
            for p in KILIT_IZINLERI:
                setattr(izin, p, False)
            kaydet()  # yarıda kalırsa da geri alınabilsin
            await kanal.set_permissions(t, overwrite=izin, reason=neden)
        metin = (f"{E['kilit']} {kanal.mention} kanalı kilitlendi. Üyeler artık bu kanala mesaj gönderemez.\n\n"
                 f"{E['onay']} **{len(eski)}** izin yazımı kilitlendi ({g.default_role}, kanala özel roller ve "
                 "üyeler). Kilit açıldığında tüm izinler eski hâline geri döndürülecek.")
    else:
        if anahtar_k not in kilitler:
            return await ctx.send(f"{E['uyari']} Bu kanal bot tarafından kilitlenmemiş.")
        eski = kilitler[anahtar_k]
        if not isinstance(eski, dict):  # önceki sürümün kaydı
            eski = {str(g.default_role.id): [eski, None]}
        for tid, degerler in eski.items():
            t = g.get_role(int(tid)) or g.get_member(int(tid))
            if not t:
                continue
            izin = kanal.overwrites_for(t)
            for p, v in zip(KILIT_IZINLERI, degerler):
                setattr(izin, p, v)
            await kanal.set_permissions(t, overwrite=izin, reason=neden)
        del kilitler[anahtar_k]
        kaydet()
        metin = (f"{E['acik']} {kanal.mention} kanalının kilidi açıldı. Üyeler yeniden mesaj gönderebilir.\n\n"
                 f"{E['onay']} **{len(eski)}** izin yazımı eski hâline geri döndürüldü.")
    await ctx.send(embed=sunucu_karti(g, f"{metin}\n{E['kalem']} **Sebep:** {sebep or 'Belirtilmedi'}", 0x2ECC71))

@bot.command(name="kilitle", aliases=["lock"])
@izin(manage_channels=True)
async def k_kilitle(ctx, kanal: typing.Optional[discord.TextChannel] = None, *, sebep: str = ""):
    await kilit(ctx, kanal or ctx.channel, True, sebep)

@bot.command(name="kilit-ac", aliases=["kilit-aç", "unlock"])
@izin(manage_channels=True)
async def k_kilitac(ctx, kanal: typing.Optional[discord.TextChannel] = None, *, sebep: str = ""):
    await kilit(ctx, kanal or ctx.channel, False, sebep)

@bot.command(name="yavas-mod")
@izin(manage_channels=True)
async def k_yavas(ctx, saniye: commands.Range[int, 0, 21600]):
    await ctx.channel.edit(slowmode_delay=saniye)
    await ctx.send(f"{E['onay']} Yavaş mod: {saniye} saniye.")

@bot.command(name="emoji-ekle")
@izin(manage_emojis=True)
async def k_emojiekle(ctx, ad: str, emoji: discord.PartialEmoji = None):
    if not emoji and not ctx.message.attachments:
        return await ctx.send("Bir özel emoji yaz veya görsel ekle.")
    veri = await (emoji.read() if emoji else ctx.message.attachments[0].read())
    yeni = await ctx.guild.create_custom_emoji(name=ad, image=veri, reason=str(ctx.author))
    await ctx.send(f"{E['onay']} Eklendi: {yeni}")

# ================= SCRIM SİSTEMİ =================
PUANLAR = {"1": [10, 6, 5, 4, 3, 2, 1, 1], "2": [15, 12, 10, 8, 6, 4, 2, 1, 1, 1, 1, 1],
           "3": [12, 9, 8, 7, 6, 5, 4, 3, 2, 1]}

def puanlar():
    return {**PUANLAR, **({"Özel": ayar("ozel_puan")} if ayar("ozel_puan") else {})}
ILK_SLOT, SON_SLOT = 3, 25
KIRMIZI, MOR, ACIK_MAVI, YESIL = 0xE50914, 0x7C3AED, 0x3498DB, 0x1E8E3E
TABLO = D.setdefault("tablo", {})
for _k, _v in {"takimlar": [], "maclar": {}, "logolar": {}, "taglar": {}, "oyuncular": {}}.items():
    TABLO.setdefault(_k, _v)

def anahtar(ad):
    return ad.strip().replace("İ", "i").casefold()

def takim_ismi(slot):
    i = slot - ILK_SLOT
    return TABLO["takimlar"][i] if 0 <= i < len(TABLO["takimlar"]) else f"TAKIM {slot}"

def kullanabilir(uye):
    return sahip(uye.id) or yetkili_mi(uye) or any(r.id == ayar("k_rol") for r in uye.roles)

def scrim_karti(guild, metin, renk=KIRMIZI, baslik=None):
    resim = sunucu_resmi(guild)
    e = discord.Embed(description=metin, color=renk, timestamp=discord.utils.utcnow())
    e.set_author(name=baslik or guild.name, icon_url=resim)
    e.set_thumbnail(url=resim)
    e.set_footer(text=ALT_YAZI, icon_url=bot.user.display_avatar.url)
    return e

def logo_hazirla(veri):
    img = Image.open(io.BytesIO(veri))
    img.load()
    img = img.convert("RGBA")
    img.thumbnail((256, 256))
    cikti = io.BytesIO()
    img.save(cikti, "PNG")
    return base64.b64encode(cikti.getvalue()).decode()

def gorsel_ekleri(msg):
    return [a for a in msg.attachments
            if a.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and a.size <= 8_000_000]

async def logo_kaydet(msg, uzerine=True):
    ad = takim_adi(msg).partition("|")[0].strip()
    ekler = gorsel_ekleri(msg)
    if not ad or not ekler or (not uzerine and anahtar(ad) in TABLO["logolar"]):
        return False
    try:
        veri = logo_hazirla(await ekler[0].read())
    except (OSError, discord.HTTPException, Image.DecompressionBombError):
        return False
    TABLO["logolar"][anahtar(ad)] = [veri, msg.author.id, int(time.time())]
    kaydet()
    return True

def logo_resmi(ad, boyut=40):
    kayit = TABLO["logolar"].get(anahtar(ad))
    veri = kayit[0] if kayit else (ayar("v_logo") if ayar("v_acik") else None)
    if not veri:
        return None
    img = Image.open(io.BytesIO(base64.b64decode(veri))).convert("RGBA")
    img = logo_kirp(img, ayar("kirpma", "zemin"))
    img.thumbnail((boyut, boyut))
    tuval = Image.new("RGBA", (boyut, boyut))
    tuval.paste(img, ((boyut - img.width) // 2, (boyut - img.height) // 2))
    return tuval

def logo_kirp(img, mod):
    """'yok': dokunma, 'saydam': saydam boşluğu kes, 'zemin': tek renk arka planı da sil."""
    if mod not in ("saydam", "zemin"):
        return img
    if mod == "zemin":
        kose = img.getpixel((0, 0))
        if kose[3] > 0:
            for n in ((0, 0), (img.width - 1, 0), (0, img.height - 1), (img.width - 1, img.height - 1)):
                p = img.getpixel(n)
                if p[3] and sum(abs(p[k] - kose[k]) for k in range(3)) < 40:
                    ImageDraw.floodfill(img, n, (0, 0, 0, 0), thresh=40)
    kutu = img.getchannel("A").getbbox()
    return img.crop(kutu) if kutu else img

def png_dosya(img, ad):
    cikti = io.BytesIO()
    img.save(cikti, "PNG")
    cikti.seek(0)
    return discord.File(cikti, ad)

FONTLAR = [("DejaVuSans", "Düz"), ("DejaVuSerif", "Tırnaklı"), ("DejaVuSansMono", "Daktilo")]

def tablo_yazisi():
    ad = ayar("tb_font", "DejaVuSans") + ("-Bold" if ayar("tb_kalin", True) else "") + ".ttf"
    try:
        return ImageFont.truetype(ad, ayar("tb_boyut", 22))
    except OSError:
        return ImageFont.load_default(ayar("tb_boyut", 22))

def tablo_resmi(baslik, sutunlar, satirlar):
    """satirlar: (slot veya sıra, takım adı, [sütun değerleri])"""
    img = Image.new("RGBA", (1000, 150 + 54 * len(satirlar)), (22, 25, 45, 255))
    ciz = ImageDraw.Draw(img)
    yaz(ciz, 30, 25, ALT_YAZI[:30], yazi_tipi(22), (140, 145, 170))
    yaz(ciz, 30, 55, baslik, yazi_tipi(36), (255, 255, 255))
    xs = [920 - 120 * (len(sutunlar) - 1 - n) for n in range(len(sutunlar))]
    for x, ad in zip(xs, sutunlar):
        yaz(ciz, x, 105, ad, yazi_tipi(18), (140, 145, 170), True)
    for n, (no, ad, degerler) in enumerate(satirlar):
        y = 140 + n * 54
        ciz.rounded_rectangle((20, y, 980, y + 48), 8, fill=(34, 39, 66))
        yaz(ciz, 36, y + 11, str(no), tablo_yazisi(), tuple(ayar("tb_renk", 0x00BFFF).to_bytes(3, "big")))
        if logo := logo_resmi(ad):
            img.paste(logo, (90, y + 4), logo)
        yaz(ciz, 145, y + 11, ad[:30], tablo_yazisi(), (255, 255, 255))
        for x, v in zip(xs, degerler):
            yaz(ciz, x, y + 11, str(v), tablo_yazisi(), (255, 255, 255), True)
    return png_dosya(img, "tablo.png")

def puan_durumu(mac_no=None):
    puan, toplam = puanlar().get(ayar("puan", "1"), PUANLAR["1"]), {}  # slot: maç, kill, puan
    for no, mac in list(TABLO["maclar"].items()):
        if mac_no and no != str(mac_no):
            continue
        for slot, sira, kill in mac:
            t = toplam.setdefault(slot, [0, 0, 0])
            t[0] += 1
            t[1] += kill
            t[2] += kill + (puan[sira - 1] if sira <= len(puan) else 0)
    liste = sorted(toplam.items(), key=lambda x: (x[1][2], x[1][1]), reverse=True)
    return [(n, takim_ismi(slot), v) for n, (slot, v) in enumerate(liste, 1)]

def tablo_adresi():
    kok = os.getenv("RENDER_EXTERNAL_URL")
    return f"{kok}/tablo" if kok else None

# ---------- Slot listesi ----------
def takim_ekle(satir):
    """'NGX ESPORT [NGX]' satırını listeye ekler, eklediyse slot numarasını döner."""
    tag = re.search(r"\[([^\]]{1,10})\]", satir)
    ad = re.sub(r"\[[^\]]*\]", "", satir).partition("|")[0].strip()[:40]
    if not ad:
        return None
    if tag:
        TABLO["taglar"][anahtar(ad)] = tag[1].strip()
    if anahtar(ad) in map(anahtar, TABLO["takimlar"]) or len(TABLO["takimlar"]) > SON_SLOT - ILK_SLOT:
        return None
    TABLO["takimlar"].append(ad)
    return len(TABLO["takimlar"]) - 1 + ILK_SLOT

class KayitButonu(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Slot Al", style=discord.ButtonStyle.primary, custom_id="slot:al")
    async def al(self, i, _):
        async def kaydol(it, ad, tag):
            if str(it.user.id) in TABLO.setdefault("alanlar", {}):
                return "Zaten bir slot aldın."
            slot = takim_ekle(f"{ad.replace('[', '')} [{tag}]" if tag else ad.replace("[", ""))
            if not slot:
                return "Takım eklenemedi: listede var veya slotlar dolu."
            TABLO["alanlar"][str(it.user.id)] = slot
            kaydet()
            return f"{E['onay']} Slotun: **{slot}**"

        await i.response.send_modal(Form("Slot Al", [yazi_alani("Takım adı", "NGX ESPORT"),
                                                     yazi_alani("Tag (opsiyonel)", "NGX", False)], kaydol))

@bot.command(name="kayit-ac", aliases=["kayıt-aç"])
async def s_kayitac(ctx, kanal: discord.TextChannel = None):
    await (kanal or ctx.channel).send(embed=scrim_karti(
        ctx.guild, "Slot almak için butona basıp takım adını yaz.", MOR, "Slot Kaydı"), view=KayitButonu())
    await ctx.message.add_reaction("✅")

# ---------- Kurulum ve kanal mesajları ----------
def tanitim(guild, anahtar_adi, rol):
    p = PREFIX
    if anahtar_adi == "k_komut":
        e = discord.Embed(title="📖 Komut Kullanma", color=MOR, description=
            f"Tüm komutlar için **`{p}yardım`** (ya da `/yardım`) yaz. Sayfalar, filtre ve komut detayları "
            f"menüde.\nPrefix: `{p}` veya `EN!`")
    elif anahtar_adi == "k_slot":
        e = discord.Embed(title="📝 Slot Oluştur", color=MOR, description=
            "Takım listesini **alt alta, her satıra bir takım** yazıp gönder. Bot slotları **3–25** arası "
            "sırayla verir, onaylar ve ✅ ile işaretler.\n\n**Örnek:**\n```\nFF ESPORTS\nNGX ESPORT [NGX]\n"
            "X esports\n```\n`[TAG]` yazarsan takım tagı da kaydedilir (optik okuma için). Slot almak için "
            f"`{p}kayit-ac` ile buton da açabilirsin.")
    else:
        e = discord.Embed(title="🖼️ Logo Yükleme Kanalı", color=ACIK_MAVI, description=
            f"- Bu kanalı sadece {rol.mention} rolüne sahip olan kullanıcılar kullanabilir.\n"
            "- Yükleyeceğiniz logolar **PNG, JPG veya WEBP** formatında olmalıdır.")
        e.set_thumbnail(url=sunucu_resmi(guild))
    e.set_footer(text=ALT_YAZI, icon_url=bot.user.display_avatar.url)
    return e

def optik_rehberi():
    view = ui.LayoutView()
    parca = [
        ui.TextDisplay(f"## {E['baslik']} {ALT_YAZI} Optik Scrim Botu\n### 🔵 Oyuncu tagları için doğru kullanım:\n"
                       f"{E['ileri']} Oyuncu tagları ekran görüntülerinizi, taglar yazarak atmalısınız."),
        ui.MediaGallery(discord.MediaGalleryItem("attachment://ornek_taglar.jpg")),
        ui.Separator(),
        ui.TextDisplay("### 👁️ Maç sonucu ekran görüntüleri için doğru kullanım:\n"
                       f"{E['ileri']} Maç sonucu ekran görüntülerinizi, oynanan maç numarası ile birlikte atmalısınız."),
        ui.MediaGallery(discord.MediaGalleryItem("attachment://ornek_sonuc.jpg")),
        ui.TextDisplay(f"{E['uyari']} **Uyarı:** Maç sonucu ekran görüntülerinizi atmadan önce oyuncu tagları "
                       "ekran görüntülerinizi atmanız gerekmektedir."),
    ]
    view.add_item(ui.Container(*parca, accent_colour=KIRMIZI))
    dosyalar = [discord.File(KLASOR / ad, ad) for ad in ("ornek_taglar.jpg", "ornek_sonuc.jpg")
                if (KLASOR / ad).exists()]
    if len(dosyalar) < 2:  # örnek görseller yüklenmemişse yalnızca metin
        for p in [x for x in parca if isinstance(x, ui.MediaGallery)]:
            view.children[0].remove_item(p)
        dosyalar = []
    return {"view": view, "files": dosyalar}

@bot.command(name="scrim-kurulum")
@izin(administrator=True)
async def s_kurulum(ctx):
    def icerik():
        alanlar = [("kanal", ad, goster(k, "kanal"), aciklama) for k, ad, aciklama in (
            ("k_slot", "Slot Kanalı", "Takım listesi buraya yazılır."), ("k_logo", "Logo Kanalı", "Takım logoları yüklenir."),
            ("k_komut", "Komut Kanalı", "Scrim komutları burada kullanılır."),
            ("k_optik", "Optik Kanalı", "Ekran görüntüleri buraya atılır."))]
        return ("Scrim botunun ihtiyaç duyduğu rolü ve kanalları kurar. Yeniden kullanırsanız yalnızca eksikler kurulur.",
                alanlar, f"{E['baslat']} **İşlemi Başlat** butonuna bastığınızda kurulum başlar.")

    async def baslat(i):
        return await kurulum_yap(i.guild)

    await panel(ctx, "Scrim Kurulum", icerik, [], baslat=baslat)

async def kurulum_yap(g):
    rol = g.get_role(ayar("k_rol", 0)) or await g.create_role(name="Scrim Bot Kullanım")
    D["ayar"]["k_rol"] = rol.id
    gizli = {g.default_role: discord.PermissionOverwrite(view_channel=False),
             rol: discord.PermissionOverwrite(view_channel=True, send_messages=True),
             g.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)}
    kategori = g.get_channel(ayar("k_kategori", 0)) or await g.create_category("Scrim Bot", overwrites=gizli)
    D["ayar"]["k_kategori"] = kategori.id
    for k, ad in (("k_slot", "slot-oluştur"), ("k_logo", "logo-yükle"),
                  ("k_komut", "komut-kullanma"), ("k_optik", "optik-hesaplama")):
        if not g.get_channel(ayar(k, 0)):
            kanal = await g.create_text_channel(ad, category=kategori)
            D["ayar"][k] = kanal.id
            kaydet()
            if k == "k_optik":
                await kanal.send(**optik_rehberi())
            else:
                await kanal.send(embed=tanitim(g, k, rol))
    kaydet()
    return f"{E['onay']} Kurulum tamam. Yetkililerine {rol.mention} rolünü ver."

# ---------- Komutlar ----------
@bot.command(name="slotlar")
async def s_slotlar(ctx):
    if not TABLO["takimlar"]:
        return await ctx.send("Listede takım yok. Takım adlarını slot kanalına yaz.")
    await ctx.send(file=tablo_resmi("SLOT LİSTESİ", [],
                                    [(n, t, []) for n, t in enumerate(TABLO["takimlar"], ILK_SLOT)]))

@bot.command(name="mac", aliases=["maç"])
async def s_mac(ctx, no: commands.Range[int, 1, 20], *, satirlar: str):
    kayit = []
    for satir in satirlar.strip().splitlines():
        p = satir.split()
        if len(p) != 3 or not all(x.isdigit() for x in p):
            return await ctx.send(f"Hatalı satır: `{satir[:50]}`. Biçim: `slot sıra kill`")
        slot, sira, kill = map(int, p)
        if not ILK_SLOT <= slot <= SON_SLOT or not 1 <= sira <= 25 or kill > 99:
            return await ctx.send(f"Geçersiz değer: `{satir[:50]}`")
        kayit.append([slot, sira, kill])
    if len({x[0] for x in kayit}) != len(kayit) or len({x[1] for x in kayit}) != len(kayit):
        return await ctx.send("Aynı slot veya sıra iki kez yazılmış.")
    TABLO["maclar"][str(no)] = kayit
    kaydet()
    await ctx.send(f"{E['onay']} {no}. maç kaydedildi ({len(kayit)} takım).")

@bot.command(name="sonuclar", aliases=["sonuçlar", "livescore"])
async def s_sonuclar(ctx, mac_no: int = None):
    liste = puan_durumu(mac_no)
    if not liste:
        return await ctx.send("Henüz maç girilmedi.")
    await ctx.send(file=tablo_resmi(f"{mac_no}. MAÇ" if mac_no else "SONUÇLAR", ["MAÇ", "KİLL", "PUAN"], liste))

class PuanPaneli(ui.View):
    def __init__(self, ctx):
        super().__init__(timeout=300)
        self.ctx = ctx
        for no in PUANLAR:
            b = ui.Button(label=f"{no}. Puan Sistemi", style=discord.ButtonStyle.secondary)
            b.callback = lambda i, no=no: self.sec(i, no)
            self.add_item(b)
        for etiket, fn in (("Özel Puan Ayarla", self.ozel), ("Özel Sistemi Seç", lambda i: self.sec(i, "Özel"))):
            b = ui.Button(label=etiket, style=discord.ButtonStyle.primary)
            b.callback = fn
            self.add_item(b)

    async def ozel(self, i):
        if not kullanabilir(i.user):
            return await i.response.send_message("Yetkin yok.", ephemeral=True)

        async def yaz_puan(it, metin):
            sayilar = re.findall(r"\d+", metin)
            if not sayilar or len(sayilar) > 25 or any(int(x) > 100 for x in sayilar):
                return "1. sıradan başlayarak en fazla 25 puan yazın, örnek: 10 6 5 4 3 2 1 1"
            D["ayar"].update(ozel_puan=[int(x) for x in sayilar], puan="Özel")
            kaydet()

        await i.response.send_modal(Form("Özel Puan Sistemi", [yazi_alani("Puanlar (1. sıradan)", "10 6 5 4 3 2 1 1")], yaz_puan))

    async def sec(self, i, no):
        if not kullanabilir(i.user) or no not in puanlar():
            return await i.response.send_message("Yetkin yok veya sistem tanımlı değil.", ephemeral=True)
        D["ayar"]["puan"] = no
        kaydet()
        await i.response.edit_message(embed=puan_karti(i.guild), view=self)

def puan_karti(guild):
    secili = ayar("puan", "1")
    liste = "\n".join(f"{n}. {'█' * p} {p}" for n, p in enumerate(puanlar().get(secili, PUANLAR["1"]), 1))
    return scrim_karti(guild, f"Bu botta kullanılan sıralama puanları:\n```\n{liste}\n```\n"
        f"✅ **Seçili Sistem**\n{secili}\\. Puan Sistemi\n🎯 **Kill Puanı**\nHer kill 1 puan\n"
        f"{E['baslik']} **Tavsiye Edilen**\n1\\. Puan Sistemi", baslik="Puan Sistemi")

@bot.command(name="puan-sistemi")
async def s_puan(ctx):
    await ctx.send(embed=puan_karti(ctx.guild), view=PuanPaneli(ctx))

@bot.command(name="tablo-temizle")
async def s_temizle(ctx, onay: str = ""):
    if onay != "onayla":
        return await ctx.send(f"Takımlar ve maçlar silinecek. Onay: `{PREFIX}tablo-temizle onayla`")
    for k in ("takimlar", "maclar", "taglar", "oyuncular"):
        TABLO[k].clear()
    TABLO.pop("alanlar", None)
    TABLO.pop("oyuncu_kill", None)
    kaydet()
    await ctx.send(f"{E['onay']} Tablo temizlendi.")

@bot.command(name="oto-logo-yukle", aliases=["oto-logo-yükle"])
async def s_otologo(ctx):
    yeni, mevcut, taranan, okunamayan, eski = {}, {}, 0, 0, 0
    async with ctx.typing():
        async for m in ctx.channel.history(limit=200):  # yeniden eskiye: her takımın son logosu alınır
            taranan += 1
            if m.author.bot or not m.attachments:
                continue
            ad = takim_adi(m).partition("|")[0].strip()
            k = anahtar(ad)
            if not sade(ad) or not gorsel_ekleri(m):
                okunamayan += 1
            elif k in yeni or k in mevcut:
                eski += 1
            else:
                (mevcut if k in TABLO["logolar"] else yeni)[k] = m
    await ctx.send(view=LogoOnay(ctx.author.id, yeni, mevcut, taranan, okunamayan, eski))

class LogoOnay(ui.LayoutView):
    def __init__(self, sahip, yeni, mevcut, taranan, okunamayan, eski):
        super().__init__(timeout=600)
        self.sahip, self.yeni, self.mevcut = sahip, yeni, mevcut
        self.add_item(ui.Container(
            ui.TextDisplay(f"## 👁️ Logolar Bulundu\nBu kanaldaki son {taranan} mesaj tarandı. Aşağıdaki "
                           "butonlardan biriyle kaydı başlatabilirsiniz."),
            ui.Separator(),
            ui.TextDisplay(f"```\n🆕 Yeni logo: {len(yeni)} takım\n🔁 Logosu zaten olan: {len(mevcut)} takım\n"
                           f"❌ Okunamayan mesaj: {okunamayan}\n📎 Aynı takımın eski mesajı: {eski}\n```"),
            ui.Separator(),
            ui.ActionRow(buton("Yalnız Yenileri Kaydet", "onay", self.yeniler, disabled=not yeni)),
            ui.ActionRow(buton("Var Olanları da Değiştir", "sifirla", self.hepsi, disabled=not (yeni or mevcut))),
            ui.ActionRow(buton("Vazgeç", "red", self.vazgec)),
            accent_colour=0xFFEB3B))

    async def interaction_check(self, i):
        if i.user.id == self.sahip:
            return True
        await i.response.send_message("Bu işlemi yalnızca komutu yazan yapabilir.", ephemeral=True)
        return False

    async def kaydet_logolar(self, i, degistir):
        self.stop()
        await i.response.defer()
        yeni = degisen = hatali = 0
        for m in [*self.yeni.values(), *(self.mevcut.values() if degistir else [])]:
            vardi = anahtar(takim_adi(m).partition("|")[0]) in TABLO["logolar"]
            if await logo_kaydet(m, True):
                degisen, yeni = degisen + vardi, yeni + (not vardi)
            else:
                hatali += 1
        metin = f"**{yeni} yeni logo** kaydedildi. " + (
            f"{degisen} takımın logosu değiştirildi." if degistir
            else f"Logosu zaten olan {len(self.mevcut)} takımın logosuna dokunulmadı.")
        if hatali:
            metin += f"\n{hatali} görsel okunamadı."
        view = ui.LayoutView()
        view.add_item(ui.Container(ui.TextDisplay(f"## 🖼️ Logolar Kaydedildi\n{metin}"), accent_colour=YESIL))
        await i.edit_original_response(view=view)

    async def yeniler(self, i):
        await self.kaydet_logolar(i, False)

    async def hepsi(self, i):
        await self.kaydet_logolar(i, True)

    async def vazgec(self, i):
        self.stop()
        view = ui.LayoutView()
        view.add_item(ui.Container(ui.TextDisplay(f"{E['red']} İptal edildi, hiçbir logo kaydedilmedi.")))
        await i.response.edit_message(view=view)

@bot.command(name="optik-test")
async def s_optik_test(ctx):
    """Tesseract'ı küçük bir deneme görseliyle denetler."""
    if not ocr_hazir():
        return await ctx.send(f"{E['red']} Tesseract kurulu değil. Render'da Dockerfile ile kurulum gerekiyor.")
    img = Image.new("L", (600, 200), 255)
    ImageDraw.Draw(img).text((60, 60), "VAREN 7391", font=yazi_tipi(70), fill=0)
    okunan = await asyncio.to_thread(ocr_metin, img)
    if "7391" not in okunan:
        return await ctx.send(f"{E['uyari']} Tesseract çalışıyor ama deneme görselini doğru okuyamadı.")
    await ctx.send(f"{E['onay']} Optik hazır (yerel OCR, dil: {OCR_DIL[0]}).")

@bot.command(name="logo-kontrol")
async def s_logokontrol(ctx, *, ad: str):
    kayit = TABLO["logolar"].get(anahtar(ad))
    if not kayit:
        return await ctx.send("Bu takımın logosu yok.")
    await ctx.send(f"Yükleyen: <@{kayit[1]}> • <t:{kayit[2]}:f>",
                   file=discord.File(io.BytesIO(base64.b64decode(kayit[0])), "logo.png"))

@bot.command(name="logo-sil")
async def s_logosil(ctx, *, ad: str):
    silindi = TABLO["logolar"].pop(anahtar(ad), None)
    kaydet()
    await ctx.send("Logo silindi." if silindi else "Bu takımın logosu yok.")

KIRPMA_MODLARI = (("yok", "📌 Kırpma", "Logolar atıldığı gibi yüklenir, hiçbir müdahale yapılmaz."),
                  ("saydam", "🏁 Saydam kenarı at", "Yalnız saydam boşluk kesilir, zemini olan logo aynen kalır."),
                  ("zemin", "🖼️ Düz arka planı da at (Tavsiye edilen)",
                   "Beyaz ya da tek renk düz zemin silinir, logo saydam PNG olur ve kenarı kesilir."))

class KirpmaPaneli(ui.LayoutView):
    def __init__(self):
        super().__init__(timeout=300)
        self.ciz()

    def ciz(self):
        self.clear_items()
        secili = ayar("kirpma", "zemin")
        parca = [ui.TextDisplay(f"## 🖼️ Logo Kırpma\n{E['ileri']} Seçtiğiniz mod bottaki bütün logolara uygulanır "
                                "ve sonuç görsellerindeki çizimi değiştirir.")]
        for mod, ad, aciklama in KIRPMA_MODLARI:
            parca += [ui.Separator(), ui.Section(ui.TextDisplay(f"**{ad}**\n{aciklama}"), accessory=buton(
                "Seçili" if mod == secili else "Seç", "onay" if mod == secili else "olustur", self.sec(mod),
                disabled=mod == secili))]
        self.add_item(ui.Container(*parca, accent_colour=MAVI))

    def sec(self, mod):
        async def fn(i):
            if not kullanabilir(i.user):
                return await i.response.send_message("Yetkin yok.", ephemeral=True)
            D["ayar"]["kirpma"] = mod
            kaydet()
            self.ciz()
            await i.response.edit_message(view=self)
        return fn

@bot.command(name="logo-kirpma", aliases=["logo-kırpma"])
async def s_kirpma(ctx):
    await ctx.send(view=KirpmaPaneli())

# ---------- Varsayılan logo ----------
HAZIR_LOGOLAR = {"Altın": (255, 193, 7), "Mor": (124, 58, 237), "Mavi": (0, 191, 255), "Kırmızı": (231, 76, 60)}

def hazir_logo(renk):
    img = Image.new("RGBA", (128, 128))
    ciz = ImageDraw.Draw(img)
    ciz.polygon([(64, 6), (116, 26), (108, 88), (64, 122), (20, 88), (12, 26)], fill=renk)
    yaz(ciz, 64, 30, ALT_YAZI[:1].upper(), yazi_tipi(56), (255, 255, 255), True)
    cikti = io.BytesIO()
    img.save(cikti, "PNG")
    return base64.b64encode(cikti.getvalue()).decode()

def ornek_logo_resmi():
    """KAPALIYKEN / AÇIKKEN karşılaştırması."""
    img = Image.new("RGBA", (1036, 392), (18, 18, 24, 255))
    ciz = ImageDraw.Draw(img)
    logo = Image.open(io.BytesIO(base64.b64decode(ayar("v_logo") or hazir_logo(HAZIR_LOGOLAR["Altın"]))))
    logo = logo.convert("RGBA").resize((48, 48))
    for x, baslik, renk, acik in ((30, "KAPALIYKEN", (231, 76, 60), False), (556, "AÇIKKEN", (46, 204, 113), True)):
        ciz.rounded_rectangle((x, 45, x + 450, 362), 16, outline=renk, width=3)
        yaz(ciz, x + 30, 14, baslik, yazi_tipi(24), renk)
        for n, ad in enumerate((f"{ALT_YAZI.split()[0]} Esports", "Araba Esports", "Türkiye Esports")):
            y = 70 + n * 95
            ciz.rounded_rectangle((x + 15, y, x + 435, y + 80), 10, fill=(32, 34, 46))
            yaz(ciz, x + 35, y + 26, str(n + 1), yazi_tipi(24), (150, 150, 170))
            if acik or n == 0:
                img.paste(logo, (x + 80, y + 16), logo)
            yaz(ciz, x + 145, y + 26, ad, yazi_tipi(26), (255, 255, 255))
    yaz(ciz, 518, 180, "→", yazi_tipi(40), (255, 255, 255), True)
    return png_dosya(img, "ornek_logo.png")

class VarsayilanLogo(ui.LayoutView):
    def __init__(self, ctx):
        super().__init__(timeout=600)
        self.ctx = ctx
        self.ciz()

    def ciz(self):
        self.clear_items()
        acik = bool(ayar("v_acik"))
        self.add_item(ui.Container(
            ui.Section(ui.TextDisplay(f"## 🖼️ Varsayılan Logo\n{E['ileri']} Logosu olmayan takımlar görsellerde "
                                      "seçtiğiniz logoyla çizilir."),
                       accessory=ui.Thumbnail(sunucu_resmi(self.ctx.guild))),
            ui.MediaGallery(discord.MediaGalleryItem("attachment://ornek_logo.png")),
            ui.Separator(),
            ui.Section(ui.TextDisplay("**👁️ Seçili Logo**\nHazır logolardan birini seçebilir ya da kendi "
                                      "logonuzu yükleyebilirsiniz."),
                       accessory=buton("Logo Seç", "olustur", self.sec)),
            ui.Separator(),
            ui.Section(ui.TextDisplay("**🔵 Sistem Durumu**\nSistem açıkken logosu olmayan takımlar seçili "
                                      "logoyla çizilir."),
                       accessory=buton("Sistem Durumu", "acik" if acik else "kapali", self.degistir)),
            accent_colour=KIRMIZI))

    async def interaction_check(self, i):
        if kullanabilir(i.user):
            return True
        await i.response.send_message("Yetkin yok.", ephemeral=True)
        return False

    async def yenile(self, mesaj):
        self.ciz()
        await mesaj.edit(view=self, attachments=[ornek_logo_resmi()])

    async def degistir(self, i):
        await i.response.defer()
        D["ayar"]["v_acik"] = not ayar("v_acik")
        if ayar("v_acik") and not ayar("v_logo"):
            D["ayar"]["v_logo"] = hazir_logo(HAZIR_LOGOLAR["Altın"])
        kaydet()
        await self.yenile(i.message)

    async def sec(self, i):
        menu = ui.Select(placeholder="Hazır logo seç",
                         options=[discord.SelectOption(label=a) for a in HAZIR_LOGOLAR])
        panel_mesaji = i.message

        async def secildi(it):
            await it.response.defer()
            D["ayar"].update(v_logo=hazir_logo(HAZIR_LOGOLAR[menu.values[0]]), v_acik=True)
            kaydet()
            await self.yenile(panel_mesaji)

        menu.callback = secildi
        view = ui.View(timeout=120)
        view.add_item(menu)
        await i.response.send_message(f"Kendi logon için görsel ekleyip `{PREFIX}varsayilan-logo` yaz.",
                                      view=view, ephemeral=True)

@bot.command(name="varsayilan-logo", aliases=["varsayılan-logo"])
async def s_vlogo(ctx):
    if ekler := gorsel_ekleri(ctx.message):
        try:
            D["ayar"].update(v_logo=logo_hazirla(await ekler[0].read()), v_acik=True)
        except (OSError, Image.DecompressionBombError):
            return await ctx.send("Görsel okunamadı.")
        kaydet()
    await ctx.send(view=VarsayilanLogo(ctx), file=ornek_logo_resmi())

# ---------- Optik ayarları ----------
MODLAR = {"tam": ("Tam Otomatik Kullanım (Tavsiye Edilen)", "Sadece maç içerisindeki slotlar ile tamamen "
                  "otomatik bir şekilde botu kullanmanıza olanak sağlar.", "acik"),
          "yari": ("Yarı Otomatik (Taglı) Kullanım", "Tüm takımların taglarını girerek eski sistem usulü "
                   "botu kullanmanıza olanak sağlar.", "bilgi")}

@bot.command(name="optik-ayarlari", aliases=["optik-ayarları"])
async def s_optik_ayar(ctx):
    secili = ayar("o_mod", "tam")
    menu = ui.Select(placeholder="Kullanım tercihini seçin", options=[
        discord.SelectOption(label=ad, description=ac[:100], value=k, emoji=E[ikon], default=k == secili)
        for k, (ad, ac, ikon) in MODLAR.items()])

    async def secildi(i):
        if not kullanabilir(i.user):
            return await i.response.send_message("Yetkin yok.", ephemeral=True)
        D["ayar"]["o_mod"] = menu.values[0]
        kaydet()
        for o in menu.options:
            o.default = o.value == menu.values[0]
        await i.response.edit_message(view=view)

    menu.callback = secildi
    view = ui.View(timeout=300)
    view.add_item(menu)
    await ctx.send(view=view, embed=scrim_karti(ctx.guild,
        "Bu menü üzerinden optik eklentinin ayarlarını yapılandırabilirsiniz. Yaptığınız her seçim hemen "
        "kaydedilir ve sonraki okumalarda geçerli olur.\n\n⚙️ **Kullanım Tercihi**\nBu menü üzerinden botun "
        "kullanım tercihini yapılandırabilirsiniz."))

# ---------- Optik okuma ----------
# İlke: emin olunmayan hiçbir şey tabloya yazılmaz; sonuçlar yetkili onayından sonra kaydedilir.
TAG_ISTEGI, SONUC_ISTEGI = "slot", "sonuc"

# ---------- Yerel OCR (Tesseract): yapay zekâ servisi kullanılmaz ----------
def ocr_maske(img, esik, kanal="min"):
    """Açık renkli yazıyı siyah, zemini beyaz yapar. 'min' kanalı altın zemini de eler."""
    r, g, b = img.split()
    birlestir = ImageChops.darker if kanal == "min" else ImageChops.lighter
    return birlestir(birlestir(r, g), b).point(lambda v: 0 if v > esik else 255)

def ocr_metin(img, ayar_="--psm 7"):
    return pytesseract.image_to_string(img, lang=OCR_DIL[0], config=ayar_).strip()

def ocr_kirp(img, kutu, esik, kanal="min", olcek=4):
    x0, y0, x1, y1 = (int(v) for v in kutu)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(img.width, x1), min(img.height, y1)
    if x1 - x0 < 3 or y1 - y0 < 3:
        return Image.new("L", (20, 20), 255)
    parca = img.crop((x0, y0, x1, y1))
    parca = parca.resize((parca.width * olcek, parca.height * olcek), Image.BICUBIC)
    return ImageOps.expand(ocr_maske(parca, esik, kanal), 20, fill=255)

def ocr_sayi(img, kutu, denemeler):
    """En az iki deneme aynı sayıyı vermeli; yoksa None (tahmin edilmez)."""
    oylar = {}
    for esik, kanal, psm in denemeler:
        m = ocr_metin(ocr_kirp(img, kutu, esik, kanal), f"--psm {psm} -c tessedit_char_whitelist=0123456789")
        if m.isdigit() and len(m) <= 2:
            n = int(m)
            oylar[n] = oylar.get(n, 0) + 1
            if oylar[n] >= 2:
                return n
    return None

SAYI_DENEMELERI = ((130, "min", 7), (150, "min", 10), (115, "min", 8), (170, "max", 7), (130, "max", 10))

def ocr_kumeler(maske, bosluk):
    """Mürekkepli sütun kümeleri: [(x0, x1)]."""
    sut = maske.point(lambda v: 255 if v < 128 else 0)
    dolu = [sut.crop((i, 0, i + 1, sut.height)).getbbox() is not None for i in range(sut.width)]
    kumeler = []
    for i, d in enumerate(dolu):
        if d:
            if kumeler and i - kumeler[-1][1] <= bosluk:
                kumeler[-1][1] = i
            else:
                kumeler.append([i, i])
    return kumeler

def ocr_delikler(glif):
    """Glifin içindeki kapalı boşlukların yükseklik oranları (büyükten küçüğe)."""
    g = ImageOps.expand(glif.point(lambda v: 0 if v < 128 else 255), 2, fill=255)
    ImageDraw.floodfill(g, (0, 0), 128)
    oranlar = []
    for _ in range(4):
        kutu = g.point(lambda v: 255 if v == 255 else 0).getbbox()
        if not kutu:
            break
        parca = g.crop((kutu[0], kutu[1], kutu[2], kutu[1] + 1))
        bas = (kutu[0] + list(parca.tobytes()).index(255), kutu[1])
        ImageDraw.floodfill(g, bas, 200)
        delik = g.point(lambda v: 255 if v == 200 else 0).getbbox()
        ImageDraw.floodfill(g, bas, 128)
        yukseklik = (delik[3] - delik[1]) / max(1, glif.height)
        if yukseklik > 0.12:
            oranlar.append(yukseklik)
    return sorted(oranlar, reverse=True)

def ocr_kill(img, x, y, adim):
    """'N eleme' satırında rakam kümesini ayırıp okur. Emin değilse None."""
    x0, y0 = int(x - adim * 1.3), int(y - adim * 0.36)
    parca = img.crop((x0, y0, int(x + adim * 2.2), int(y + adim * 0.36)))
    parca = parca.resize((parca.width * 6, parca.height * 6), Image.BICUBIC)
    oylar = {}
    for esik in (125, 105, 145, 90):
        maske = ocr_maske(parca, esik)
        kumeler = ocr_kumeler(maske, adim * 6 * 0.085)
        kelime = next((i for i, (a, b) in enumerate(kumeler) if b - a > adim * 6 * 0.6), None)
        if not kelime:
            continue
        a, b = kumeler[kelime - 1]
        rakam = maske.crop((a, 0, b + 1, maske.height))
        kutu = ImageOps.invert(rakam).getbbox()
        if not kutu:
            continue
        glif = rakam.crop(kutu)
        delik = ocr_delikler(glif)
        dar = glif.width < glif.height * 0.75
        if dar and len(delik) == 1 and delik[0] >= 0.55 and glif.width > glif.height * 0.3:
            oylar[0] = oylar.get(0, 0) + 2  # tek ve uzun boşluk: sıfır
            continue
        rakam = ImageOps.expand(glif, 30, fill=255)
        for psm in (10, 8):
            m = ocr_metin(rakam, f"--psm {psm} -c tessedit_char_whitelist=0123456789")
            if not m and not delik and glif.width < glif.height * 0.45:
                m = "1"  # dar tek çizgi
            if m.isdigit() and len(m) <= 2:
                oylar[int(m)] = oylar.get(int(m), 0) + 1
    sirali_oy = sorted(oylar.items(), key=lambda o: o[1], reverse=True)
    if sirali_oy and sirali_oy[0][1] >= 3 and (len(sirali_oy) == 1 or sirali_oy[0][1] >= 2 * sirali_oy[1][1]):
        return sirali_oy[0][0]
    return None

def ocr_capalar(img):
    """'eleme' yazıları satırların yerini verir. Döner: [(x, orta_y, yükseklik)] ve tüm kelimeler."""
    olcek = max(1, round(2600 / img.width))
    buyuk = img.resize((img.width * olcek, img.height * olcek), Image.BICUBIC)
    capalar, kelimeler = [], []
    for esik in (125, 110, 145):
        d = pytesseract.image_to_data(ocr_maske(buyuk, esik), lang=OCR_DIL[0], config="--psm 11",
                                      output_type=pytesseract.Output.DICT)
        for i, w in enumerate(d["text"]):
            if not w.strip():
                continue
            x, y, h = d["left"][i] / olcek, (d["top"][i] + d["height"][i] / 2) / olcek, d["height"][i] / olcek
            kelimeler.append((x, y, d["width"][i] / olcek, w.strip(), esik))
            temiz = re.sub(r"[^a-z]", "", w.lower())
            if temiz and max(difflib.SequenceMatcher(None, temiz[:8], c).ratio() for c in ("eleme", "skor")) >= 0.66:
                if not any(abs(x - a) < 40 and abs(y - b) < 14 for a, b, _ in capalar):
                    capalar.append((x, y, h))
    return capalar, kelimeler

def ocr_sutunlar(capalar, genislik):
    sutunlar = []
    for c in sorted(capalar):
        if sutunlar and c[0] - sutunlar[-1][-1][0] < genislik * 0.06:
            sutunlar[-1].append(c)
        else:
            sutunlar.append([c])
    return [sorted(s, key=lambda c: c[1]) for s in sutunlar if len(s) >= 2]

def ocr_bloklar(img, satirlar, ad_sol, adim):
    """Büyük boşluk veya siyah ayraç çizgisi yeni takım demektir."""
    gri = img.convert("L")
    def ayrac(y0, y1):
        x0, x1 = max(0, int(ad_sol - adim * 1.2)), max(1, int(ad_sol - adim * 0.4))
        parlak = lambda y: ImageStat.Stat(gri.crop((x0, y, x1, y + 1))).mean[0]
        zemin = parlak(int(y0))
        return zemin > 45 and any(parlak(y) < zemin * 0.3 for y in range(int(y0), int(y1)))
    bloklar = [[satirlar[0]]]
    for onceki, s in zip(satirlar, satirlar[1:]):
        if s - onceki > adim * 1.55 or len(bloklar[-1]) >= 4 or ayrac(onceki, s):
            bloklar.append([])
        bloklar[-1].append(s)
    return bloklar

def ocr_duzen(img):
    """Her sütun için (x_eleme, ad_sol, satır aralığı, bloklar)."""
    capalar, kelimeler = ocr_capalar(img)
    for s in ocr_sutunlar(capalar, img.width):
        x = sorted(c[0] for c in s)[len(s) // 2]
        ys = [c[1] for c in s]
        farklar = sorted(b - a for a, b in zip(ys, ys[1:]) if b - a > 8)
        if not farklar:
            continue
        adim = farklar[len(farklar) // 3]
        solar = []
        for y in ys:
            satirda = [k[0] for k in kelimeler if abs(k[1] - y) < adim * 0.35 and x - img.width * 0.34 < k[0] < x - adim
                       and len(re.sub(r"[^A-Za-z0-9]", "", k[3])) >= 3]
            if satirda:
                solar.append(min(satirda))
        if solar:
            ad_sol = sorted(solar)[len(solar) // 2]
            yield x, ad_sol, adim, ocr_bloklar(img, ys, ad_sol, adim)

def ocr_ad(img, ad_sol, x, y, adim):
    ham = ocr_metin(ocr_kirp(img, (ad_sol - adim * 0.45, y - adim * 0.43, x - adim * 0.95, y + adim * 0.43), 125))
    ham = re.sub(r"\s*[/|(\[]\s*[0OoQ]?\s*$", "", ham.split("\n")[0])
    return ham.strip(" .,:;|_-—'\"‘’“”")[:40]

def ocr_boyutla(img):
    """Arayüz ekran yüksekliğiyle ölçeklenir; hep aynı boyutta okunur."""
    return img.resize((round(img.width * 800 / img.height), 800), Image.LANCZOS)

def ocr_sirala(siralar, sol):
    """Bir sütundaki takımlar ardışıktır. En az iki tutarlı okuma yoksa numara atanmaz."""
    farklar = {}
    for i, s in enumerate(siralar):
        if s is not None:
            farklar[s - i] = farklar.get(s - i, 0) + 1
    sirali_fark = sorted(farklar.items(), key=lambda f: f[1], reverse=True)
    if sirali_fark and sirali_fark[0][1] >= 2 and (len(sirali_fark) == 1 or sirali_fark[0][1] > sirali_fark[1][1]):
        return [sirali_fark[0][0] + i for i in range(len(siralar))]
    # sol paneldeki 1. takımda numara yerine kupa simgesi vardır
    if sol and len(siralar) == 2 and siralar[1] == 2:
        return [1, 2]
    return [None] * len(siralar)

def ocr_sonuc(img):
    img, takimlar = ocr_boyutla(img), []
    for x, ad_sol, adim, bloklar in ocr_duzen(img):
        sutun = []
        for blok_ in bloklar:
            oyuncular = []
            for y in blok_:
                ad = ocr_ad(img, ad_sol, x, y, adim)
                if ad:
                    kill = ocr_kill(img, x, y, adim)
                    oyuncular.append({"name": ad, "kills": kill})
            orta = (blok_[0] + blok_[-1]) / 2
            sira = ocr_sayi(img, (ad_sol - adim * 3.0, orta - adim * 0.7, ad_sol - adim * 0.9, orta + adim * 0.7),
                            SAYI_DENEMELERI)
            if oyuncular:
                sutun.append({"rank": sira if sira and 1 <= sira <= 25 else None, "players": oyuncular})
        for t, no in zip(sutun, ocr_sirala([t["rank"] for t in sutun], x < img.width * 0.55)):
            t["rank"] = no if no and 1 <= no <= 25 else None
        takimlar += sutun
    return {"teams": takimlar}

def ocr_slot(img):
    img, slotlar = ocr_boyutla(img), []
    for x, ad_sol, adim, bloklar in ocr_duzen(img):
        for blok_ in bloklar:
            no = ocr_sayi(img, (ad_sol - adim * 2.2, blok_[0] - adim * 0.7, ad_sol - adim * 0.1, blok_[0] + adim * 0.7),
                          ((110, "max", 7), (140, "max", 8), (90, "max", 10), (170, "max", 7)))
            oyuncular = [a for a in (ocr_ad(img, ad_sol, x - adim * 0.8, y, adim) for y in blok_) if a]
            if no and oyuncular:
                slotlar.append({"slot": no, "players": oyuncular})
    return {"slots": slotlar}

OCR_DIL = ["eng"]

def ocr_hazir():
    """Tesseract kurulu mu? Kuruluysa Türkçe dil paketini de kullanır."""
    try:
        diller = pytesseract.get_languages()
    except (OSError, pytesseract.TesseractError):
        return False
    OCR_DIL[0] = "tur+eng" if "tur" in diller else "eng"
    return True

async def optik_oku(msg, istek):
    if not ocr_hazir():
        raise RuntimeError("Sunucuda Tesseract kurulu değil. Render servisini Dockerfile ile kurun.")
    oku, alan = (ocr_slot, "slots") if istek == TAG_ISTEGI else (ocr_sonuc, "teams")
    toplam, basla = [], time.perf_counter()
    for ek in gorsel_ekleri(msg)[:10]:
        img = Image.open(io.BytesIO(await ek.read())).convert("RGB")
        toplam += (await asyncio.to_thread(oku, img))[alan]
    print(f"Optik okuma: {time.perf_counter() - basla:.1f} sn, {len(gorsel_ekleri(msg)[:10])} görsel")
    return {alan: toplam}

HARF_ESLE = str.maketrans("ışğüöçøæ", "isguocoa")
KARISAN = str.maketrans({"0": "o", "1": "i", "l": "i", "5": "s"})

def sade(ad):
    ad = unicodedata.normalize("NFKC", str(ad)).replace("İ", "i").casefold().translate(HARF_ESLE)
    return "".join(h for h in ad if h.isalnum())

def benzerlik(a, b):
    """0 = farklı, 1 = aynı. Kısa adlarda yalnızca tam eşleşme kabul edilir."""
    x, y = sade(a), sade(b)
    if not x or not y:
        return 0
    if x == y:
        return 1
    if min(len(x), len(y)) < 4:
        return 0
    x, y = x.translate(KARISAN), y.translate(KARISAN)
    if x == y:
        return 0.95
    oran = difflib.SequenceMatcher(None, x, y, autojunk=False).ratio()
    return oran if oran >= 0.8 else 0

def kazanan_slot(oylar, oyuncu_sayisi, kesin):
    """En az 2 oyuncu aynı slotu göstermeli ve başka slot bu kadar güçlü olmamalı."""
    if not oylar:
        return None, 0
    sirali_oy = sorted(oylar.items(), key=lambda x: x[1], reverse=True)
    slot, oy = sirali_oy[0]
    ikinci = sirali_oy[1][1] if len(sirali_oy) > 1 else 0
    tek = oyuncu_sayisi == 1 and oy == 1 and slot in kesin
    if (oy >= 2 and ikinci < 2 and oy > ikinci) or (tek and not ikinci):
        return slot, oy
    return None, oy

def kadro_eslestir(oyuncular, kadrolar):
    """kadrolar: {slot: [ad]} — bir oyuncu iki slota benziyorsa oy vermez."""
    oylar, kesin, kullanilan = {}, set(), set()
    for o in oyuncular:
        puanlar = []
        for slot, kadro in kadrolar.items():
            puan, ad = max(((benzerlik(o, k), k) for k in kadro), default=(0, ""))
            if puan:
                puanlar.append((puan, int(slot), ad))
        puanlar.sort(reverse=True)
        if not puanlar or (len(puanlar) > 1 and puanlar[0][0] - puanlar[1][0] < 0.08):
            continue
        puan, slot, ad = puanlar[0]
        if (slot, ad) in kullanilan:
            continue
        kullanilan.add((slot, ad))
        oylar[slot] = oylar.get(slot, 0) + 1
        if puan >= 0.95:
            kesin.add(slot)
    return kazanan_slot(oylar, len(oyuncular), kesin)

def tag_eslestir(oyuncular, taglar):
    """taglar: {slot: tag} — aynı tag iki takımdaysa kullanılmaz, en uzun eşleşen tag sayılır."""
    temiz = {s: sade(t) for s, t in taglar.items() if len(sade(t)) >= 2}
    tekil = {s: t for s, t in temiz.items() if list(temiz.values()).count(t) == 1}
    oylar = {}
    for o in oyuncular:
        uyan = [(len(t), s) for s, t in tekil.items() if sade(o).startswith(t)]
        if uyan:
            slot = max(uyan)[1]
            oylar[slot] = oylar.get(slot, 0) + 1
    return kazanan_slot(oylar, len(oyuncular), set(oylar))

def ayni_oyuncu(liste, ad):
    return next((k for k in liste if benzerlik(k, ad) >= 0.9), None)

def takimlari_birlestir(veri):
    """Okunan blokları sıraya göre birleştirir. Döner: {sıra: {ad: kill}}, {sıra: {uyarı}}, genel uyarılar."""
    takimlar, uyari, genel, numarasiz = {}, {}, [], []
    for t in veri.get("teams", []):
        oyuncular = []
        for o in t.get("players", []):
            ad, kill = str(o.get("name", "")).strip()[:40], o.get("kills")
            if sade(ad):
                oyuncular.append((ad, kill if isinstance(kill, int) and 0 <= kill <= 60 else None))
        sira = t.get("rank")
        if not isinstance(sira, int) or not 1 <= sira <= 25:
            numarasiz.append(oyuncular)
            continue
        takim = takimlar.setdefault(sira, {})
        for ad, kill in oyuncular:
            eski = ayni_oyuncu(takim, ad)
            if eski is None:
                takim[ad] = kill
            elif takim[eski] is None:
                takim[eski] = kill
            elif kill is not None and takim[eski] != kill:
                uyari.setdefault(sira, set()).add("kill çelişiyor")
    for sira, takim in takimlar.items():
        for ad, kill in list(takim.items()):
            if kill is None:
                uyari.setdefault(sira, set()).add(f"kill okunamadı: {ad[:14]}")
                takim[ad] = 0
        if len(takim) > 4:
            uyari.setdefault(sira, set()).add("4'ten fazla oyuncu")
        for diger, d in takimlar.items():
            if diger != sira and any(ayni_oyuncu(d, ad) for ad in takim):
                uyari.setdefault(sira, set()).add(f"oyuncu {diger}. sırada da var")
    tum = [ad for t in takimlar.values() for ad in t]
    if any(not ayni_oyuncu(tum, ad) for blok_ in numarasiz for ad, _ in blok_):
        genel.append("Sıra numarası görünmeyen bir takım var; o ekranı tekrar atın.")
    eksik = [n for n in range(1, max(takimlar, default=0)) if n not in takimlar]
    if eksik:
        genel.append("Görünmeyen sıralar: " + ", ".join(map(str, eksik)))
    return takimlar, uyari, genel

def okumalari_karsilastir(a, b, uyari):
    """İki bağımsız okuma uyuşmuyorsa o sırayı işaretler."""
    for sira in set(a) | set(b):
        x, y = a.get(sira, {}), b.get(sira, {})
        ayni = len(x) == len(y) and all((k := ayni_oyuncu(y, ad)) and y[k] == kill for ad, kill in x.items())
        if not ayni:
            uyari.setdefault(sira, set()).add("iki okuma uyuşmadı")

def sonuc_isle(veri, ikinci=None):
    takimlar, uyari, genel = takimlari_birlestir(veri)
    if ikinci is not None:
        b = takimlari_birlestir(ikinci)[0]
        okumalari_karsilastir(takimlar, b, uyari)
        for sira in set(b) - set(takimlar):
            takimlar[sira] = b[sira]
    tam = ayar("o_mod", "tam") == "tam"
    taglar = {n: TABLO["taglar"].get(anahtar(ad), "") for n, ad in enumerate(TABLO["takimlar"], ILK_SLOT)}
    satirlar = {}
    for sira, oyuncular in sorted(takimlar.items()):
        slot, oy = (kadro_eslestir(list(oyuncular), TABLO["oyuncular"]) if tam
                    else tag_eslestir(list(oyuncular), taglar))
        satirlar[sira] = {"slot": slot, "kill": sum(oyuncular.values()), "oy": oy, "oyuncular": oyuncular,
                          "uyari": sorted(uyari.get(sira, ()))}
        adaylar = [n for n, t in taglar.items() if len(sade(t)) >= 2 and any(sade(o).startswith(sade(t)) for o in oyuncular)]
        if slot is None and len(adaylar) > 1:
            satirlar[sira]["uyari"].append("aday slotlar: " + ", ".join(map(str, adaylar)))
    for slot in {s["slot"] for s in satirlar.values() if s["slot"]}:
        ayni = [s for s in satirlar.values() if s["slot"] == slot]
        if len(ayni) > 1:
            for s in ayni:
                s["slot"] = None
                s["uyari"].append(f"slot {slot} iki takıma uydu")
    return satirlar, genel

def slotlari_isle(veri, ikinci=None):
    """Döner: {slot: [ad]} (yalnızca güvenilenler), atlanan slotlar."""
    def cevir(v):
        sonuc = {}
        for s in v.get("slots", []):
            no = s.get("slot")
            if isinstance(no, int) and ILK_SLOT <= no <= SON_SLOT:
                liste = sonuc.setdefault(no, [])
                for o in s.get("players", []):
                    ad = str(o).strip()[:40]
                    if sade(ad) and not ayni_oyuncu(liste, ad):
                        liste.append(ad)
        return sonuc
    a, atlanan = cevir(veri), set()
    if ikinci is not None:
        b = cevir(ikinci)
        atlanan |= set(b) - set(a)
        for no in list(a):
            ortak = [ad for ad in a[no] if ayni_oyuncu(b.get(no, []), ad)]
            if len(ortak) < min(2, len(a[no])):
                atlanan.add(no)
                del a[no]
            else:
                a[no] = ortak
    for no in list(a):  # aynı ad iki slotta ise ayırt edici değildir
        digerleri = [ad for n, liste in a.items() if n != no for ad in liste]
        a[no] = [ad for ad in a[no] if not ayni_oyuncu(digerleri, ad)] if len(a[no]) > 1 else a[no]
    for no in [n for n, liste in a.items() if not liste or len(liste) > 4]:
        atlanan.add(no)
        del a[no]
    return a, sorted(atlanan)

def optik_sonucu(metin, baglanti=False):
    view = ui.LayoutView()
    parca = [ui.TextDisplay(f"### {E['baslik']} {ALT_YAZI} Optik Scrim Botu\n{metin}"[:3900])]
    if baglanti and tablo_adresi():
        parca += [ui.Separator(), ui.ActionRow(buton("1. E-Tabloya Git", "link", None,
                                                    discord.ButtonStyle.link, url=tablo_adresi()))]
    view.add_item(ui.Container(*parca, accent_colour=KIRMIZI))
    return view

def satir_sorunlu(s):
    return s["slot"] is None or bool(s["uyari"])

class OptikOnay(ui.LayoutView):
    """Okunan maç, yetkili onaylayana kadar tabloya yazılmaz."""
    def __init__(self, mac_no, satirlar, genel):
        super().__init__(timeout=3600)
        self.mac_no, self.satirlar, self.genel, self.mesaj = mac_no, satirlar, genel, None
        self.ciz()

    def ciz(self):
        self.clear_items()
        satir = []
        for sira, s in sorted(self.satirlar.items()):
            isaret = E["uyari"] if satir_sorunlu(s) else E["onay"]
            takim = f"slot {s['slot']} {takim_ismi(s['slot'])}" if s["slot"] else (
                "EŞLEŞMEDİ: " + ", ".join(list(s["oyuncular"])[:3]))
            ek = f" ({'; '.join(s['uyari'])})" if s["uyari"] else ""
            satir.append(f"{isaret} **{sira}.** {discord.utils.escape_markdown(takim[:60])} • {s['kill']} kill{ek}")
        sorun_var = any(map(satir_sorunlu, self.satirlar.values()))
        not_ = ("⚠️ işaretli satırları **Düzelt** ile onaylayın veya çıkarın." if sorun_var
                else "Kontrol edip **Onayla** butonuna basın.")
        metin = (f"### {E['baslik']} {self.mac_no}. maç önizlemesi\n" + "\n".join(satir)
                 + "".join(f"\n{E['uyari']} {g}" for g in self.genel) + f"\n\n{not_}")
        self.add_item(ui.Container(ui.TextDisplay(metin[:3900]), ui.ActionRow(
            buton("Onayla", "onay", self.onayla, discord.ButtonStyle.success,
                  disabled=sorun_var or not self.satirlar),
            buton("Düzelt", "kalem", self.duzelt), buton("İptal", "red", self.iptal)), accent_colour=KIRMIZI))

    async def interaction_check(self, i):
        if kullanabilir(i.user):
            return True
        await i.response.send_message("Yetkin yok.", ephemeral=True)
        return False

    async def on_timeout(self):
        await suresi_doldu(self)

    async def onayla(self, i):
        if any(map(satir_sorunlu, self.satirlar.values())):
            return await i.response.send_message("Önce ⚠️ satırları düzeltin.", ephemeral=True)
        self.kaydet_mac()
        await i.response.edit_message(view=self.basari())

    def kaydet_mac(self):
        TABLO["maclar"][self.mac_no] = [[s["slot"], sira, s["kill"]] for sira, s in sorted(self.satirlar.items())]
        oyuncu_kill = {}
        for s in self.satirlar.values():
            oyuncu_kill.update(s["oyuncular"])
        TABLO.setdefault("oyuncu_kill", {})[self.mac_no] = oyuncu_kill
        kaydet()

    def basari(self):
        view = optik_sonucu(f"{E['onay']} İşlem başarıyla tamamlandı. Tüm takımların verileri {E['baslik']} "
                            f"**{ALT_YAZI.split()[0]} E-Tabloya** işlendi.", True)

        async def kontrol(i):
            if not kullanabilir(i.user):
                return await i.response.send_message("Yetkin yok.", ephemeral=True)
            self.ciz()
            await i.response.edit_message(view=self)

        view.add_item(ui.ActionRow(buton("Kontrol Et / Düzelt", "kalem", kontrol)))
        return view

    async def duzelt(self, i):
        sorunlu = "\n".join(f"{n} {s['slot'] or '-'} {s['kill']}" for n, s in sorted(self.satirlar.items())
                            if satir_sorunlu(s))

        async def uygula(it, metin):
            yeni = {k: dict(v) for k, v in self.satirlar.items()}
            for satir in metin.strip().splitlines():
                p = satir.split()
                if not p or not p[0].isdigit() or not 1 <= int(p[0]) <= 25:
                    return f"Hatalı satır: {satir[:40]}"
                sira = int(p[0])
                if len(p) >= 2 and p[1] == "-":
                    yeni.pop(sira, None)
                    continue
                if len(p) != 3 or not (p[1].isdigit() and p[2].isdigit()) \
                        or not ILK_SLOT <= int(p[1]) <= SON_SLOT or int(p[2]) > 99:
                    return f"Hatalı satır: {satir[:40]} (biçim: sıra slot kill)"
                eski = yeni.get(sira, {"oyuncular": {}})
                yeni[sira] = {**eski, "slot": int(p[1]), "kill": int(p[2]), "uyari": [], "oy": 0}
            slotlar = [s["slot"] for s in yeni.values() if s["slot"]]
            if len(slotlar) != len(set(slotlar)):
                return "Aynı slot iki sıraya yazılmış; hiçbir değişiklik yapılmadı."
            self.satirlar = yeni
            self.ciz()
            await it.message.edit(view=self)

        await i.response.send_modal(Form("Düzelt", [uzun_alani(
            "sıra slot kill  (çıkarmak için: sıra -)", sorunlu)], uygula))

    async def iptal(self, i):
        self.stop()
        await i.response.edit_message(view=optik_sonucu(f"{E['red']} İptal edildi, hiçbir şey kaydedilmedi."))

async def cift_oku(msg, istek):
    """Yerel okumada ikinci okuma yok; bu yüzden sonuç her zaman önizlemede onaylanır."""
    return await optik_oku(msg, istek), None

async def optik_kanali(msg):
    if not kullanabilir(msg.author):
        rol = msg.guild.get_role(ayar("k_rol", 0))
        return await msg.reply(embed=scrim_karti(msg.guild, "Optik hesaplama kanalını kullanabilmek için "
            f"{rol.mention if rol else 'Scrim Bot Kullanım'} rolüne sahip olmanız gerekiyor. Bu rolü sunucu "
            "yetkililerinden isteyebilirsiniz."))
    metin = re.sub(r"<@!?\d+>", "", msg.content).strip().casefold()
    if bot.user in msg.mentions and metin.isdigit() and not gorsel_ekleri(msg):
        kayit = TABLO["maclar"].get(str(int(metin)))
        if not kayit:
            return await msg.reply("Bu maç henüz kaydedilmemiş.")
        satirlar = {sira: {"slot": slot, "kill": kill, "uyari": [], "oyuncular": {}, "oy": 0}
                    for slot, sira, kill in kayit}
        view = OptikOnay(str(int(metin)), satirlar, ["Elle kontrol: Düzelt ile değiştirip Onayla'ya basın."])
        view.mesaj = await msg.reply(view=view)
        return
    etiket, numara = metin.startswith("tag"), metin.isdigit() and 1 <= int(metin) <= 20
    if not gorsel_ekleri(msg) or not (etiket or numara):
        rehber = optik_rehberi()
        return await msg.reply(view=rehber["view"], files=rehber["files"])
    if len(gorsel_ekleri(msg)) > 10:
        return await msg.reply("Bir mesajda en fazla 10 görsel okunur.")
    bekle = await msg.reply(view=optik_sonucu("⏳ Görseller okunuyor, lütfen bekleyin."))
    try:
        ilk, ikinci = await cift_oku(msg, TAG_ISTEGI if etiket else SONUC_ISTEGI)
        if etiket:
            yeni, atlanan = slotlari_isle(ilk, ikinci)
            if not yeni:
                raise RuntimeError("Görsellerde güvenle okunan slot yok. Daha net görsel gönderin.")
            TABLO["oyuncular"].update({str(k): v for k, v in yeni.items()})
            for no in atlanan:
                TABLO["oyuncular"].pop(str(no), None)
            kaydet()
            sonuc = (f"{E['onay']} İşlem başarıyla tamamlandı. Tüm slot verileri sisteme kaydedildi. Artık maç "
                     "sonucu ekran görüntülerinizi gönderebilirsiniz.\n"
                     + "\n".join(f"**{k}** {takim_ismi(k)}: {', '.join(v)}" for k, v in sorted(yeni.items())))
            if atlanan:
                sonuc += f"\n{E['uyari']} Güvenle okunamayan slotlar: {', '.join(map(str, atlanan))}. Tekrar gönderin."
            return await bekle.edit(view=optik_sonucu(sonuc))
        if ayar("o_mod", "tam") == "tam" and not TABLO["oyuncular"]:
            raise RuntimeError("Önce 'taglar' yazıp slot ekran görüntülerini gönderin.")
        satirlar, genel = sonuc_isle(ilk, ikinci)
        if not satirlar:
            raise RuntimeError("Görsellerde takım okunamadı.")
        view = OptikOnay(str(int(metin)), satirlar, genel)
        view.mesaj = bekle
        yedek = ilk.get("_yedek") or bool(ikinci and ikinci.get("_yedek"))
        if yedek:
            genel.append("Yoğunluk nedeniyle yedek modelle okundu; kill ve slotları kontrol edip onaylayın.")
        temiz = ikinci is not None and not genel and not any(map(satir_sorunlu, satirlar.values()))
        if temiz:  # iki okuma aynı ve her takım eşleşti
            view.kaydet_mac()
            await bekle.edit(view=view.basari())
        else:
            await bekle.edit(view=view)
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError, OSError, asyncio.TimeoutError,
            aiohttp.ClientError, Image.DecompressionBombError) as hata:
        neden = str(hata) if isinstance(hata, RuntimeError) else "Görseller okunamadı, tekrar deneyin."
        await bekle.edit(view=optik_sonucu(f"{E['red']} {neden}"))

OPTIK_KILIDI = asyncio.Lock()

async def sistem_kanallari(msg):
    if msg.channel.id == ayar("k_optik"):
        async with OPTIK_KILIDI:
            return await optik_kanali(msg)
    if msg.channel.id not in (ayar("k_slot"), ayar("k_logo")) or not kullanabilir(msg.author):
        return
    if msg.channel.id == ayar("k_logo"):
        if await logo_kaydet(msg):
            await msg.add_reaction("✅")
        return
    eklenen = [(s, takim_ismi(s)) for s in map(takim_ekle, msg.content.splitlines()) if s]
    kaydet()
    if eklenen:
        await msg.add_reaction("✅")
        await msg.reply("\n".join(f"**{s}.** {discord.utils.escape_markdown(a)}" for s, a in eklenen)[:2000],
                        mention_author=False)

# ================= BAŞVURU SİSTEMİ =================
VARSAYILAN_SORULAR = ["İsim ve yaşın?", "Tecrübelerin?", "Aktiflik süren?", "Neler yapabilirsin?",
                      "Sadece bizimle çalışabilir misin?"]

class BasvuruButonu(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Başvuru Yap", style=discord.ButtonStyle.secondary, custom_id="basvuru:yap")
    async def yap(self, i, _):
        uid = i.user.id
        if uid in D.setdefault("basvuru", {}).values():
            return await i.response.send_message("Bekleyen bir başvurun var.", ephemeral=True)
        sorular = ayar("sorular", VARSAYILAN_SORULAR)
        alanlar = [ui.Label(text=s[:45], component=ui.TextInput(
            style=discord.TextStyle.paragraph, max_length=500)) for s in sorular]

        async def gonderildi(it, *cevaplar):
            kanal = it.guild.get_channel(ayar("b_log", 0))
            if not kanal:
                return "Başvuru sistemi ayarlanmamış."
            if uid in D["basvuru"].values():
                return "Bekleyen bir başvurun var."
            u = it.user
            e = embed(f"Yeni Başvuru ({u.display_name})",
                      f"{u.mention} • {u.id}\n**Başvuru:** <t:{int(time.time())}:f>\n"
                      f"**Hesap açılışı:** <t:{int(u.created_at.timestamp())}:R>\n"
                      f"**Sunucuya katılım:** <t:{int(u.joined_at.timestamp())}:R>", "uye")
            for soru, cevap in zip(sorular, cevaplar):
                e.add_field(name=soru[:256], value=cevap[:1024] or "-", inline=False)
            e.set_thumbnail(url=u.display_avatar.url)
            msg = await kanal.send(embed=e, view=BasvuruKarar())
            D["basvuru"][str(msg.id)] = uid
            kaydet()
            return f"{E['onay']} Başvurun iletildi. Sonuç özel mesajla bildirilecek."

        await i.response.send_modal(Form("Başvuru Formu", alanlar, gonderildi))

class BasvuruKarar(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def karar(self, i, kabul):
        if not yetki(i.user).manage_roles:
            return await i.response.send_message("Rolleri Yönet izni gerekir.", ephemeral=True)
        uid = D.get("basvuru", {}).pop(str(i.message.id), None)
        if not uid:
            return await i.response.send_message("Bu başvuru sonuçlanmış.", ephemeral=True)
        await i.response.defer()
        uye = i.guild.get_member(uid)
        if kabul:
            rol = i.guild.get_role(ayar("b_rol", 0))
            if not uye or not rol or rol_uygun(rol, i.user) or not await rol_islem(uye, rol):
                D["basvuru"][str(i.message.id)] = uid
                return await i.followup.send("Rol verilemedi, ayarları kontrol et.", ephemeral=True)
        kaydet()
        sonuc = "kabul edildi" if kabul else "reddedildi"
        if uye:
            try:
                await uye.send(f"**{i.guild.name}** başvurun {sonuc}.")
            except discord.HTTPException:
                pass
        e = i.message.embeds[0]
        e.color = 0x2ECC71 if kabul else 0xE74C3C
        e.set_footer(text=f"{i.user.display_name} tarafından {sonuc}")
        await i.message.edit(embed=e, view=None)

    @ui.button(label="Kabul Et", style=discord.ButtonStyle.success, custom_id="basvuru:kabul")
    async def kabul(self, i, _):
        await self.karar(i, True)

    @ui.button(label="Reddet", style=discord.ButtonStyle.danger, custom_id="basvuru:red")
    async def reddet(self, i, _):
        await self.karar(i, False)

@bot.command(name="basvuru-sistemi", aliases=["başvuru-sistemi"])
@izin(administrator=True)
async def b_sistem(ctx):
    def icerik():
        return ("Ekip ve yetkili alımı için başvuru mesajını kurar.",
                [("kanal", "Başvuru Kanalı", goster("b_kanal", "kanal"), "Başvuru mesajının gönderileceği kanaldır."),
                 ("log", "Log Kanalı", goster("b_log", "kanal"), "Başvurular bu kanala düşer."),
                 ("rol", "Kabul Rolü", goster("b_rol", "rol"), "Kabul edilen kullanıcıya verilir.")],
                f"{E['baslat']} {BASLAT_NOTU}\nSoruları değiştirmek için: `{PREFIX}basvuru-sorular`")

    async def baslat(i, kanal, log, rol, baslik, metin):
        kanal, rol = i.guild.get_channel(kanal.id), i.guild.get_role(rol.id)
        if hata := rol_uygun(rol, i.user):
            return hata
        D["ayar"].update(b_kanal=kanal.id, b_log=log.id, b_rol=rol.id, b_baslik=baslik, b_metin=metin)
        kaydet()
        e = embed(baslik, metin, "uye")
        e.set_image(url="attachment://basvuru.png")
        await kanal.send(embed=e, view=BasvuruButonu(), file=basvuru_resmi())

    form = lambda: Form("Başvuru Kurulumu", [kanal_alani("Başvuru Kanalı"), kanal_alani("Log Kanalı"),
        rol_alani("Kabul Rolü"), dolu_alani("Mesaj Başlığı", ayar("b_baslik", f"{ctx.guild.name} Başvuru"), True),
        uzun_alani("Mesaj", ayar("b_metin", "Aşağıdaki butona tıklayıp soruları yanıtlayarak başvuru yapabilirsin. Sonuç sana özel mesajla bildirilir."))], baslat)
    await panel(ctx, "Başvuru Sistemi", icerik, ["b_kanal", "b_log", "b_rol"], form,
                resim=lambda: basvuru_resmi("onizleme.png"))

@bot.command(name="basvuru-sorular", aliases=["başvuru-sorular"])
@izin(administrator=True)
async def b_sorular(ctx):
    def icerik():
        sorular = ayar("sorular", VARSAYILAN_SORULAR)
        return ("Başvuru formundaki beş soruyu değiştirir.",
                [("bilgi", f"Soru {n}", s, "") for n, s in enumerate(sorular, 1)],
                "Soruların her biri en fazla 45 karakter olabilir.")

    async def kaydet_sorular(i, *yeni):
        D["ayar"]["sorular"] = list(yeni)
        kaydet()

    def form():
        alanlar = [ui.Label(text=f"Soru {n}", component=ui.TextInput(default=s, max_length=45))
                   for n, s in enumerate(ayar("sorular", VARSAYILAN_SORULAR), 1)]
        return Form("Başvuru Soruları", alanlar, kaydet_sorular)

    await panel(ctx, "Başvuru Soruları", icerik, ["sorular"], form, "Soruları Düzenle")

@bot.listen("on_raw_message_delete")
async def basvuru_temizle(p):
    if D.get("basvuru", {}).pop(str(p.message_id), None):
        kaydet()

# ---------- yardım menüsüne ekle ----------
KATEGORILER.insert(-1, ("uye", "Başvuru", "Ekip ve yetkili alım başvuruları", [
    ("basvuru-sistemi", "Yönetici"), ("basvuru-sorular", "Yönetici")]))
_sistem = ["slotlar", "mac 1 (alt satırlara: slot sıra kill)", "sonuclar [maç]", "puan-sistemi",
           "tablo-temizle", "oto-logo-yukle", "optik-ayarlari", "optik-test", "kayit-ac", "logo-kontrol takım", "logo-sil takım",
           "logo-kirpma", "varsayilan-logo"]
SISTEM_KOMUTLARI = {x.split()[0] for x in _sistem}
KATEGORILER.insert(-1, ("sira", "Scrim Sistemi", "Slot ve sonuç görselleri, puan sistemi ve takım logoları",
                        [("scrim-kurulum", "Yönetici")] + [(x, "Scrim Bot Kullanım") for x in _sistem]))

# ================= LOG SİSTEMİ =================
LOG_TURLERI = ["mesaj", "uye", "ceza", "ban", "ses", "kanal", "rol", "emoji", "sunucu"]
SARI_YESIL, LOG_KIRMIZI, LOG_MAVI = 0x57F287, 0xED4245, 0x3B82F6

async def yapan(guild, eylem, hedef_id):
    """Denetim kaydından işlemi yapanı bulur (Denetim Kaydını Görüntüle izni gerekir)."""
    await asyncio.sleep(1)
    try:
        async for k in guild.audit_logs(limit=6, action=eylem):
            if getattr(k.target, "id", None) == hedef_id and (discord.utils.utcnow() - k.created_at).total_seconds() < 20:
                return k.user
    except discord.HTTPException:
        pass

async def log_yaz(guild, tur, baslik, metin, detay, renk=LOG_MAVI, resim=None, icerik=None):
    if not guild or guild.id != SUNUCU_ID or not ayar("log_acik"):
        return
    kanal = guild.get_channel(ayar("log_kanallar", {}).get(tur, 0))
    if not kanal:
        return
    temiz = "\n".join(f"{k}: {str(v)[:200]}" for k, v in detay if v is not None).replace("```", "ʼʼʼ")
    e = discord.Embed(title=baslik, color=renk, timestamp=discord.utils.utcnow(),
                      description=f"`{tur.upper()} LOG`\n{metin}\n\n📄 **Detaylar**\n```yaml\n{temiz[:3000]}\n```")
    if icerik:
        e.add_field(name="📋 Mesaj İçeriği", value=f"```\n{icerik[:1000].replace('```', 'ʼʼʼ')}\n```", inline=False)
    if resim:
        e.set_thumbnail(url=resim)
    D["ayar"]["log_no"] = ayar("log_no", 0) + 1  # bir sonraki kayıtta diske yazılır
    e.set_footer(text=f"{ALT_YAZI} • #{ayar('log_no')}")
    try:
        await kanal.send(embed=e)
    except discord.HTTPException:
        pass

def kim(u):
    return f"{u.name} ({u.id})" if u else "Bilinmiyor"

@bot.listen("on_raw_message_delete")
async def log_geri_getir(p):
    m = p.cached_message
    if m and m.author == bot.user and m.embeds and p.channel_id in ayar("log_kanallar", {}).values():
        try:
            await m.channel.send(content="♻️ Silinen log yeniden gönderildi.", embed=m.embeds[0])
        except discord.HTTPException:
            pass

@bot.listen("on_message_delete")
async def log_mesaj_sil(m):
    if not m.guild or m.author.bot:
        return
    silen = await yapan(m.guild, discord.AuditLogAction.message_delete, m.author.id) or m.author
    await log_yaz(m.guild, "mesaj", "🗑️ Mesaj Silindi", f"{m.author.mention} kullanıcısının {m.channel.mention} "
        "kanalındaki mesajı silindi.", [("Kullanıcı", kim(m.author)), ("Silen", kim(silen)),
        ("Kanal", f"#{m.channel.name} ({m.channel.id})"), ("Mesaj ID'si", m.id),
        ("Ekler", ", ".join(a.filename for a in m.attachments) or None)],
        LOG_KIRMIZI, m.author.display_avatar.url, m.content or "(metin yok)")

@bot.listen("on_message_edit")
async def log_mesaj_duzenle(once, sonra):
    if once.guild and not once.author.bot and once.content != sonra.content:
        await log_yaz(once.guild, "mesaj", "✏️ Mesaj Düzenlendi", f"{once.author.mention} bir mesajını düzenledi. "
            f"[Mesaja git]({sonra.jump_url})", [("Kullanıcı", kim(once.author)), ("Kanal", f"#{once.channel}"),
            ("Eski", once.content), ("Yeni", sonra.content)])

@bot.listen("on_member_join")
async def log_katildi(u):
    await log_yaz(u.guild, "uye", "📥 Üye Katıldı", f"{u.mention} sunucuya katıldı.",
                  [("Kullanıcı", kim(u)), ("Hesap", u.created_at.strftime("%d.%m.%Y"))],
                  SARI_YESIL, u.display_avatar.url)

@bot.listen("on_member_remove")
async def log_ayrildi(u):
    atan = await yapan(u.guild, discord.AuditLogAction.kick, u.id)
    await log_yaz(u.guild, "ceza" if atan else "uye", "👢 Üye Atıldı" if atan else "📤 Üye Ayrıldı",
                  f"{u.mention} sunucudan {'atıldı' if atan else 'ayrıldı'}.",
                  [("Kullanıcı", kim(u)), ("Yetkili", kim(atan) if atan else None)],
                  LOG_KIRMIZI, u.display_avatar.url)

@bot.listen("on_member_update")
async def log_uye(once, sonra):
    g, A = sonra.guild, discord.AuditLogAction
    if once.nick != sonra.nick:
        await log_yaz(g, "uye", "📝 Takma Ad Değişti", f"{sonra.mention} adlı üyenin takma adı değişti.",
                      [("Eski", once.nick or once.name), ("Yeni", sonra.nick or sonra.name)])
    if once.roles != sonra.roles:
        y = await yapan(g, A.member_role_update, sonra.id)
        await log_yaz(g, "rol", "🎭 Üye Rolleri Değişti", f"{sonra.mention} adlı üyenin rolleri değişti.",
                      [("Yetkili", kim(y)), ("Verilen", ", ".join(r.name for r in set(sonra.roles) - set(once.roles)) or None),
                       ("Alınan", ", ".join(r.name for r in set(once.roles) - set(sonra.roles)) or None)])
    if once.timed_out_until != sonra.timed_out_until:
        y = await yapan(g, A.member_update, sonra.id)
        acik = sonra.is_timed_out()
        await log_yaz(g, "ceza", "⏳ Zaman Aşımı" if acik else "✅ Zaman Aşımı Kaldırıldı", sonra.mention,
                      [("Kullanıcı", kim(sonra)), ("Yetkili", kim(y))], LOG_KIRMIZI if acik else SARI_YESIL)

async def log_ban(guild, u, banlandi):
    eylem = discord.AuditLogAction.ban if banlandi else discord.AuditLogAction.unban
    y = await yapan(guild, eylem, u.id)
    await log_yaz(guild, "ban", "🔨 Üye Yasaklandı" if banlandi else "🔓 Yasak Kaldırıldı", u.mention,
                  [("Kullanıcı", kim(u)), ("Yetkili", kim(y))], LOG_KIRMIZI if banlandi else SARI_YESIL,
                  u.display_avatar.url)

@bot.listen("on_member_ban")
async def log_banlandi(g, u):
    await log_ban(g, u, True)

@bot.listen("on_member_unban")
async def log_ban_acildi(g, u):
    await log_ban(g, u, False)

@bot.listen("on_voice_state_update")
async def log_ses(u, a, b):
    olaylar = []
    if a.channel != b.channel:
        if not a.channel:
            olaylar.append(("🔊 Ses Kanalına Girildi", "ses kanalına katıldı", SARI_YESIL, b.channel))
        elif not b.channel:
            olaylar.append(("🔇 Ses Kanalından Çıkıldı", "ses kanalından ayrıldı", LOG_KIRMIZI, a.channel))
        else:
            olaylar.append(("🔀 Ses Kanalı Değişti", f"{a.channel.name} kanalından geçti", LOG_MAVI, b.channel))
    for alan, ac, kapa in (("self_mute", "Mikrofon Kapatıldı", "Mikrofon Açıldı"),
                           ("self_deaf", "Kulaklık Kapatıldı", "Kulaklık Açıldı"),
                           ("self_stream", "Yayın Başlatıldı", "Yayın Bitirildi")):
        if a.channel == b.channel and b.channel and getattr(a, alan) != getattr(b, alan):
            baslik = ac if getattr(b, alan) else kapa
            olaylar.append((f"🎙️ {baslik}", baslik.lower(), LOG_MAVI, b.channel))
    for baslik, eylem, renk, kanal in olaylar:
        await log_yaz(u.guild, "ses", baslik, f"{u.mention} kullanıcısı: {kanal.mention} ({eylem}).",
                      [("Kullanıcı", kim(u)), ("Kanal", f"#{kanal.name} ({kanal.id})")], renk, u.display_avatar.url)

async def log_nesne(guild, tur, baslik, nesne, eylem, renk, ek=()):
    y = await yapan(guild, eylem, nesne.id)
    await log_yaz(guild, tur, baslik, f"{y.mention if y else 'Biri'}: **{nesne.name}**",
                  [("Yetkili", kim(y)), ("Ad", f"{nesne.name} ({nesne.id})"), *ek], renk)

@bot.listen("on_guild_channel_create")
async def log_kanal_ac(k):
    await log_nesne(k.guild, "kanal", "📁 Kanal Oluşturuldu", k, discord.AuditLogAction.channel_create,
                    SARI_YESIL, [("Tür", k.type), ("Kategori", k.category or "yok")])

@bot.listen("on_guild_channel_delete")
async def log_kanal_sil(k):
    await log_nesne(k.guild, "kanal", "🗑️ Kanal Silindi", k, discord.AuditLogAction.channel_delete,
                    LOG_KIRMIZI, [("Tür", k.type), ("Kategori", k.category or "yok")])

@bot.listen("on_guild_channel_update")
async def log_kanal_duzen(a, b):
    if a.name != b.name:
        await log_nesne(b.guild, "kanal", "✏️ Kanal Güncellendi", b, discord.AuditLogAction.channel_update,
                        LOG_MAVI, [("Eski ad", a.name)])

@bot.listen("on_guild_role_create")
async def log_rol_ac(r):
    await log_nesne(r.guild, "rol", "➕ Rol Oluşturuldu", r, discord.AuditLogAction.role_create, SARI_YESIL)

@bot.listen("on_guild_role_delete")
async def log_rol_sil(r):
    await log_nesne(r.guild, "rol", "➖ Rol Silindi", r, discord.AuditLogAction.role_delete, LOG_KIRMIZI)

@bot.listen("on_guild_role_update")
async def log_rol_duzen(a, b):
    if a.name != b.name or a.permissions != b.permissions or a.colour != b.colour:
        fark = [k for k, v in b.permissions if v != getattr(a.permissions, k)]
        await log_nesne(b.guild, "rol", "✏️ Rol Güncellendi", b, discord.AuditLogAction.role_update, LOG_MAVI,
                        [("Eski ad", a.name), ("Değişen izinler", ", ".join(fark) or None)])

@bot.listen("on_guild_emojis_update")
async def log_emoji(guild, once, sonra):
    eski, yeni = {x.id: x for x in once}, {x.id: x for x in sonra}
    for i in yeni.keys() - eski.keys():
        await log_nesne(guild, "emoji", "😀 Emoji Eklendi", yeni[i], discord.AuditLogAction.emoji_create, SARI_YESIL)
    for i in eski.keys() - yeni.keys():
        await log_nesne(guild, "emoji", "🗑️ Emoji Silindi", eski[i], discord.AuditLogAction.emoji_delete, LOG_KIRMIZI)

@bot.listen("on_guild_update")
async def log_sunucu(a, b):
    if a.name != b.name or a.icon != b.icon:
        await log_yaz(b, "sunucu", "🌐 Sunucu Güncellendi", "Sunucu ayarları değiştirildi.",
                      [("Eski ad", a.name), ("Yeni ad", b.name), ("İkon değişti", "evet" if a.icon != b.icon else None)])

@bot.listen("on_webhooks_update")
async def log_webhook(kanal):
    await log_yaz(kanal.guild, "sunucu", "🌐 Webhook Güncellendi", f"{kanal.mention} kanalında webhook değişti.",
                  [("Kanal", f"#{kanal.name} ({kanal.id})")])

class LogPaneli(ui.LayoutView):
    def __init__(self, ctx):
        super().__init__(timeout=600)
        self.ctx = ctx
        self.ciz()

    def ciz(self):
        self.clear_items()
        g = self.ctx.guild
        kurulu = sum(bool(g.get_channel(i)) for i in ayar("log_kanallar", {}).values())
        acik = bool(ayar("log_acik"))
        self.add_item(ui.Container(
            ui.TextDisplay(f"## {E['baslik']} {g.name} Sunucu Log Sistemi {E['log']}"), ui.Separator(),
            ui.TextDisplay(f"### Ne işe yarar?\n{E['ileri']} Sunucuda gerçekleşen tüm olayları türlerine göre "
                "özel olarak ayrılmış log kanallarına ayrıntılı şekilde kaydeder. Tek bir kurulum butonuyla dokuz "
                "farklı log kanalı otomatik olarak oluşturulur.\n\nBir log mesajı silinirse sistem aynı bilgileri "
                "yeniden gönderir."),
            ui.Separator(),
            ui.TextDisplay(f"### Sistem Durumu\n```\nSistem Durumu: {'Açık' if acik else 'Kapalı'}\n"
                           f"Kurulu Log Kanalı: {kurulu}/9 kanal\n```"),
            ui.ActionRow(buton("Kurulum", "baslat", self.kur),
                         buton("Sistem Durumu", "acik" if acik else "kapali", self.degistir, disabled=not kurulu)),
            accent_colour=MAVI))

    async def interaction_check(self, i):
        if yetki(i.user).administrator:
            return True
        await i.response.send_message("Yönetici izni gerekir.", ephemeral=True)
        return False

    async def kur(self, i):
        await i.response.defer()
        g = i.guild
        gizli = {g.default_role: discord.PermissionOverwrite(view_channel=False),
                 g.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)}
        kategori = g.get_channel(ayar("log_kategori", 0)) or await g.create_category(
            f"{ALT_YAZI.split()[0]} Log Kanalları", overwrites=gizli)
        kanallar = D["ayar"].setdefault("log_kanallar", {})
        D["ayar"]["log_kategori"] = kategori.id
        for tur in LOG_TURLERI:
            if not g.get_channel(kanallar.get(tur, 0)):
                kanallar[tur] = (await g.create_text_channel(f"{tur}-log", category=kategori)).id
                kaydet()
        D["ayar"]["log_acik"] = True
        kaydet()
        self.ciz()
        await i.edit_original_response(view=self)

    async def degistir(self, i):
        D["ayar"]["log_acik"] = not ayar("log_acik")
        kaydet()
        self.ciz()
        await i.response.edit_message(view=self)

@bot.command(name="log-sistemi")
@izin(administrator=True)
async def l_sistem(ctx):
    await ctx.send(view=LogPaneli(ctx))

# ================= DESTEK SİSTEMİ =================
D.setdefault("destek", {})
D.setdefault("degerlendirme", {})

def afis(baslik, alt1, alt2, dosya):
    img = Image.new("RGBA", (1000, 320), (24, 29, 56, 255))
    ciz = ImageDraw.Draw(img)
    yaz(ciz, 560, 30, ALT_YAZI.split()[0].lower(), yazi_tipi(190), (33, 39, 72), True)
    ciz.rounded_rectangle((70, 105, 270, 215), 18, fill=(88, 101, 242))
    ciz.ellipse((105, 128, 145, 168), fill=(255, 255, 255))
    ciz.rounded_rectangle((95, 172, 155, 196), 12, fill=(255, 255, 255))
    for y in (132, 156, 180):
        ciz.rounded_rectangle((170, y, 245, y + 8), 4, fill=(200, 205, 250))
    yaz(ciz, 320, 100, baslik, yazi_tipi(56), (255, 255, 255))
    yaz(ciz, 320, 180, alt1, yazi_tipi(24), (190, 195, 220))
    yaz(ciz, 320, 218, alt2, yazi_tipi(20), (140, 145, 170))
    return png_dosya(img, dosya)

def destek_resmi(dosya="destek.png"):
    return afis("DESTEK TALEBİ", "Ekibimiz en kısa sürede sizinle ilgilenecek.",
                "Sorununuzu ayrıntılı anlatmanız çözümü hızlandırır.", dosya)

def basvuru_resmi(dosya="basvuru.png"):
    return afis("BAŞVURU", "Ekibimize katılmak için ilk adım.", "Butona bas, soruları cevapla, gerisini bize bırak.", dosya)

def yetki_tablosu():
    """Destek panelindeki yetkili izinleri görseli."""
    rol = bot.get_guild(SUNUCU_ID).get_role(ayar("t_yetkili") or 0) if ayar("t_yetkili") else None
    img = Image.new("RGBA", (1000, 260), (22, 25, 45, 255))
    ciz = ImageDraw.Draw(img)
    yaz(ciz, 30, 20, "Yetkili İzinleri", yazi_tipi(34), (255, 255, 255))
    sutunlar = ("GÖR", "YAZ", "DOSYA", "KAPAT", "KİŞİ EKLE")
    yaz(ciz, 40, 95, "ROL", yazi_tipi(18), (140, 145, 170))
    ciz.rounded_rectangle((20, 130, 980, 220), 10, fill=(34, 39, 66))
    yaz(ciz, 40, 160, rol.name[:22] if rol else "Rol seçilmedi", yazi_tipi(24), (255, 255, 255))
    for n, ad in enumerate(sutunlar):
        x = 420 + n * 125
        yaz(ciz, x, 95, ad, yazi_tipi(18), (140, 145, 170), True)
        ciz.ellipse((x - 16, 158, x + 16, 190), fill=(46, 204, 113) if rol else (90, 95, 120))
        if rol:
            ciz.line((x - 8, 174, x - 2, 181, x + 9, 167), fill=(255, 255, 255), width=4)
    return png_dosya(img, "onizleme.png")

DESTEK_KILIDI = asyncio.Lock()

class DestekIslem(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Desteği Sonlandır", emoji="🗑️", custom_id="destek:kapat")
    async def kapat(self, i, _):
        t = D["destek"].get(str(i.channel.id))
        if not t or not (i.user.id == t["uye"] or destek_yetkilisi(i.user, "kapat")):
            return await i.response.send_message("Bu talebi kapatamazsın.", ephemeral=True)

        async def bitir(it, sebep):
            await destek_kapat(it.channel, it.user, sebep or "Belirtilmedi")

        await i.response.send_modal(Form("Desteği Sonlandır",
                                         [yazi_alani("Kapanma sebebi", "Sorun çözüldü", False)], bitir))

    @ui.button(label="Kullanıcı Ekle", emoji="👤", custom_id="destek:ekle")
    async def ekle(self, i, _):
        if not destek_yetkilisi(i.user, "ekle"):
            return await i.response.send_message("Bu iznin yok.", ephemeral=True)
        menu, view, kanal = ui.UserSelect(placeholder="Kullanıcı seç"), ui.View(timeout=60), i.channel

        async def secildi(it):
            await kanal.set_permissions(menu.values[0], view_channel=True, send_messages=True)
            await it.response.edit_message(content=f"{menu.values[0].mention} eklendi.", view=None)

        menu.callback = secildi
        view.add_item(menu)
        await i.response.send_message(view=view, ephemeral=True)

    @ui.button(label="Sesli Destek Aç", emoji="🎧", custom_id="destek:ses")
    async def ses(self, i, _):
        t = D["destek"].get(str(i.channel.id))
        if not t or not destek_yetkilisi(i.user, "ses"):
            return await i.response.send_message("Yalnızca yetkililer.", ephemeral=True)
        if i.guild.get_channel(t.get("ses", 0)):
            return await i.response.send_message("Sesli destek zaten açık.", ephemeral=True)
        await i.response.defer(ephemeral=True)
        ses = await i.guild.create_voice_channel(i.channel.name, category=i.channel.category,
                                                 overwrites=i.channel.overwrites)
        t["ses"] = ses.id
        kaydet()
        await i.followup.send(f"Sesli kanal: {ses.mention}", ephemeral=True)

async def destek_kapat(kanal, kapatan, sebep):
    t = D["destek"].pop(str(kanal.id), None)
    if not t:
        return
    satirlar, mesajlar = [], []
    async for m in kanal.history(limit=2000, oldest_first=True):
        mesajlar.append(m)
        ek = " ".join(a.url for a in m.attachments)
        satirlar.append(f"[{m.created_at:%d.%m.%Y %H:%M}] {m.author.name}: {m.content} {ek}".rstrip())
    dokum = "\n".join(satirlar).encode()
    sure = int(time.time()) - t["zaman"]
    uye = kanal.guild.get_member(t["uye"])
    e = discord.Embed(title=f"{kanal.guild.name} • Destek Talebi Bilgileri", color=MAVI, description=
        f"**Açan:** <@{t['uye']}>\n**Kapatan:** {kapatan.mention}\n**Açılış:** <t:{t['zaman']}:f>\n"
        f"**Kapanış:** <t:{int(time.time())}:f>\n**Toplam süre:** {sure // 3600} saat {sure % 3600 // 60} dakika\n"
        f"**Yazılan mesaj:** {len(satirlar)}\n**Kapanma sebebi:** {sebep}")
    jeton = secrets.token_urlsafe(24)
    dokumler = D.setdefault("dokumler", {})
    sayfa = dokum_html(kanal.name, mesajlar[-400:])
    dokumler[jeton] = sayfa
    while len(dokumler) > 30:
        dokumler.pop(next(iter(dokumler)))
    D.setdefault("kapanan", []).append({"ad": kanal.name, "uye": t["uye"], "zaman": int(time.time()), "sure": sure})
    del D["kapanan"][:-200]
    if kok := os.getenv("RENDER_EXTERNAL_URL"):
        e.add_field(name="Konuşma Kaydı", value=f"[Görüntüle]({kok}/dokum/{jeton})")
    await gonder(ayar("t_log"), embed=e, files=[discord.File(io.BytesIO(dokum), f"{kanal.name}.txt"),
                                                discord.File(io.BytesIO(sayfa.encode()), f"{kanal.name}.html")])
    if uye:
        try:
            msg = await uye.send(embed=e, file=discord.File(io.BytesIO(dokum), f"{kanal.name}.txt"),
                                 view=Degerlendirme())
            D["degerlendirme"][str(msg.id)] = kanal.name
        except discord.HTTPException:
            pass
    kaydet()
    if ses := kanal.guild.get_channel(t.get("ses", 0)):
        await ses.delete()
    await kanal.delete(reason=f"Destek kapatıldı: {kapatan}")

class Degerlendirme(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.select(custom_id="destek:puan", placeholder="Henüz puan verilmedi",
               options=[discord.SelectOption(label="⭐" * n, value=str(n)) for n in range(1, 6)])
    async def puan(self, i, menu):
        ad = D["degerlendirme"].pop(str(i.message.id), None)
        if not ad:
            return await i.response.send_message("Bu talep zaten puanlandı.", ephemeral=True)
        kaydet()
        await i.response.edit_message(view=None)
        await i.followup.send("Değerlendirmen için teşekkürler!")
        await gonder(ayar("t_log"), content=f"**{ad}** değerlendirmesi: {'⭐' * int(menu.values[0])}")

@bot.listen("on_guild_channel_delete")
async def destek_temizle(k):
    if D["destek"].pop(str(k.id), None):
        kaydet()

@bot.command(name="destek-sistemi")
@izin(administrator=True)
async def d_sistem(ctx):
    def icerik():
        return ("Destek mesajını kurar. Kullanıcılar butona basarak destek talebi açar.",
                [("kanal", "Destek Mesajı Kanalı", goster("t_kanal", "kanal"), "Butonlu mesaj buraya gönderilir."),
                 ("log", "Log Kanalı", goster("t_log", "kanal"), "Kapanan taleplerin dökümü buraya düşer."),
                 ("rol", "Yetkili Rolü", goster("t_yetkili", "rol"), "Destek taleplerini görür ve yönetir.")],
                f"{E['baslat']} {BASLAT_NOTU}\nKara liste: `{PREFIX}destek-karaliste @üye`")

    async def baslat(i, kanal, log, rol, metin):
        kanal = i.guild.get_channel(kanal.id)
        D["ayar"].update(t_kanal=kanal.id, t_log=log.id, t_yetkili=rol.id, t_metin=metin)
        kaydet()
        e = discord.Embed(color=MAVI, description=metin)
        e.set_author(name=i.guild.name, icon_url=sunucu_resmi(i.guild))
        e.set_thumbnail(url=sunucu_resmi(i.guild))
        e.set_image(url="attachment://destek.png")
        await kanal.send(embed=e, view=DestekAc(), file=destek_resmi())

    form = lambda: Form("Destek Kurulumu", [kanal_alani("Destek Mesajı Kanalı"), kanal_alani("Log Kanalı"),
        rol_alani("Yetkili Rolü"), uzun_alani("Destek Mesajı", ayar("t_metin", "Destek ekibimizle iletişime geçmek için aşağıdaki `🎫 Destek Talebi Oluştur` butonuna tıklayarak destek talebi oluşturabilirsin.\n\n> ⚠️ **NOT:** Gereksiz veya amacı dışında açılan destek talepleri ceza almanıza sebep olabilir."))], baslat)
    await panel(ctx, "Destek Sistemi", icerik, ["t_kanal", "t_log", "t_yetkili"], form, resim=yetki_tablosu)

@bot.command(name="destek-karaliste")
@izin(administrator=True)
async def d_kara(ctx, uye: discord.Member):
    liste = D["ayar"].setdefault("t_kara", [])
    engellendi = uye.id not in liste
    liste.append(uye.id) if engellendi else liste.remove(uye.id)
    kaydet()
    await ctx.send(f"{E['onay']} {uye.mention} {'engellendi' if engellendi else 'engeli kaldırıldı'}.")

KATEGORILER.insert(-1, ("log", "Log ve Destek", "Sunucu logları ve destek talepleri", [
    ("log-sistemi", "Yönetici"), ("destek-sistemi", "Yönetici"), ("destek-karaliste @üye", "Yönetici")]))

# ================= GUARD (KORUMA) SİSTEMİ =================
# anahtar: (ad, varsayılan limit, saniye)  — limit aşılınca ceza uygulanır
MESAJ_KORUMALARI = {
    "mesaj": ("Mesaj Spam", 6, 8), "resim": ("Resim Spam", 4, 15), "emoji": ("Emoji Spam", 12, 1),
    "etiket": ("Etiket Spam", 6, 15), "webhook": ("Webhook Spam", 5, 10), "everyone": ("Everyone/Here", 0, 1),
    "toplu_etiket": ("Toplu Etiket", 5, 1), "rol_etiket": ("Yüksek Üyeli Rol Etiketi", 25, 1),
    "etiketlenebilir": ("Etiketlenebilir Roller", 0, 1), "reklam": ("Reklam Engel", 0, 1),
    "buyuk_harf": ("Büyük Harf (%)", 70, 1), "flood": ("Flood", 12, 1), "cikartma": ("Çıkartma Spam", 3, 15),
    "tepki": ("Tepki Spam", 8, 10), "scam": ("Scam Engel", 0, 1),
    "resim_reklam": ("Resimde Reklam", 0, 1)}
SUNUCU_KORUMALARI = {
    "webhook_create": ("Webhook Oluşturma", 2, 60), "webhook_delete": ("Webhook Silme", 2, 60),
    "webhook_update": ("Webhook Düzenleme", 2, 60), "guild_update": ("Sunucu Güncelleme", 0, 60),
    "automod_rule_create": ("AutoMod Ekleme", 2, 60), "automod_rule_delete": ("AutoMod Silme", 0, 60),
    "automod_rule_update": ("AutoMod Düzenleme", 1, 60), "bot_add": ("Bot Ekleme", 0, 60),
    "emoji_create": ("Emoji Oluşturma", 5, 60), "emoji_delete": ("Emoji Silme", 2, 60),
    "emoji_update": ("Emoji Düzenleme", 3, 60), "channel_create": ("Kanal Oluşturma", 3, 60),
    "channel_delete": ("Kanal Silme", 1, 60), "channel_update": ("Kanal Düzenleme", 4, 60),
    "role_create": ("Rol Oluşturma", 3, 60), "role_delete": ("Rol Silme", 1, 60),
    "role_update": ("Rol Düzenleme", 3, 60)}
UYE_KORUMALARI = {
    "ban": ("Ban", 3, 60), "unban": ("Unban", 2, 60), "kick": ("Kick", 3, 60),
    "ban_kilidi": ("Ban Kilidi", 0, 60), "kick_kilidi": ("Kick Kilidi", 0, 60),
    "yetkili_rol_verme": ("Yetkili Rol Verme", 0, 60), "role_yetki": ("Role Yetki Ekleme", 0, 60),
    "yetkili_rol_cekme": ("Yetkili Rol Çekme", 2, 60), "rol_cekme": ("Rol Çekme", 5, 60),
    "takma_ad": ("Toplu Takma Ad", 5, 60), "zaman_asimi": ("Toplu Zaman Aşımı", 3, 60),
    "raid": ("Raid", 8, 20), "tehdit": ("Tehdit Skoru / Davranış Analizi", 10, 60),
    "thread_create": ("Alt Başlık Oluşturma", 4, 60), "thread_delete": ("Alt Başlık Silme", 2, 60),
    "scheduled_event_create": ("Etkinlik Oluşturma", 3, 60), "scheduled_event_delete": ("Etkinlik Silme", 1, 60)}
GRUPLAR = {"Spam ve Mesaj": MESAJ_KORUMALARI, "Sunucu ve Kanal": SUNUCU_KORUMALARI,
           "Üye ve Saldırı": UYE_KORUMALARI}
KORUMALAR = {**MESAJ_KORUMALARI, **SUNUCU_KORUMALARI, **UYE_KORUMALARI}
SAYAC, SILINENLER = {}, {}
SCAM_DESENI = re.compile(r"(free[-\s]?nitro|steamcommunlty|dlscord|discrod|disc0rd|nitro-gift|gift-?steam)", re.I)
LINK_DESENI = re.compile(r"(https?://|discord\.gg/|discord(app)?\.com/invite/|www\.)\S+", re.I)

def acik_mi(k):
    return k in ayar("g_acik", [])

def sayac(k, kim_id, adet=1):
    """Süre penceresindeki toplamı döner."""
    sure, simdi = ayar("g_limit", {}).get(k, KORUMALAR[k][1:])[1], time.time()
    liste = [t for t in SAYAC.get((k, kim_id), []) if simdi - t < sure] + [simdi] * adet
    SAYAC[(k, kim_id)] = liste[-200:]
    return len(liste)

def limit(k):
    return ayar("g_limit", {}).get(k, KORUMALAR[k][1:])[0]

def muaf(guild, uye_id):
    if uye_id in (guild.owner_id, bot.user.id) or uye_id in ayar("g_izin", []):
        return True
    uye = guild.get_member(uye_id)
    return bool(uye) and any(r.id in ayar("g_izin", []) for r in uye.roles)

async def guard_bildir(guild, metin):
    await gonder(ayar("g_log"), embed=discord.Embed(title="🛡️ Koruma", description=metin[:4000], color=0xED4245))

async def cezalandir(guild, uye_id, sebep, k=None):
    uye = guild.get_member(uye_id)
    ceza = ayar("g_cezalar", {}).get(k) or ayar("g_ceza", "yetki")
    try:
        if ceza == "ban":
            await guild.ban(discord.Object(uye_id), reason=sebep, delete_message_seconds=0)
        elif ceza == "sustur" and uye:
            await uye.timeout(datetime.timedelta(hours=1), reason=sebep)
        elif ceza == "kick" and uye:
            await uye.kick(reason=sebep)
        elif uye:
            roller = [r for r in uye.roles if r < guild.me.top_role and not r.managed
                      and any(getattr(r.permissions, p) for p in TEHLIKELI)]
            if roller:
                await uye.remove_roles(*roller, reason=sebep)
        sonuc = f"ceza uygulandı ({ceza})"
    except discord.HTTPException:
        sonuc = "ceza UYGULANAMADI (bot rolünü yukarı taşı)"
    await guard_bildir(guild, f"<@{uye_id}> • {sebep} • {sonuc}")

# ---------- mesaj korumaları ----------
def ihlaller(m):
    ic, uid, sonuc = m.content, m.author.id, []
    def pencere(k, adet=1):
        if acik_mi(k) and adet and sayac(k, uid, adet) > limit(k):
            sonuc.append(k)
    def aninda(k, kosul):
        if acik_mi(k) and kosul:
            sonuc.append(k)
    if m.webhook_id:
        pencere("webhook")
        return sonuc
    pencere("mesaj")
    pencere("resim", len(m.attachments))
    pencere("etiket", len(m.raw_mentions) + len(m.raw_role_mentions))
    pencere("cikartma", len(m.stickers))
    harfler = [h for h in ic if h.isalpha()]
    emoji_sayisi = len(re.findall(r"<a?:\w+:\d+>|[\U0001F300-\U0001FAFF]", ic))
    aninda("emoji", emoji_sayisi > limit("emoji"))
    aninda("everyone", "@everyone" in ic or "@here" in ic)
    aninda("toplu_etiket", len(m.raw_mentions) + len(m.raw_role_mentions) > limit("toplu_etiket"))
    aninda("rol_etiket", any(len(r.members) > limit("rol_etiket") for r in m.role_mentions))
    aninda("etiketlenebilir", any(r.id not in ayar("g_roller", []) for r in m.role_mentions))
    aninda("reklam", bool(LINK_DESENI.search(ic)))
    aninda("buyuk_harf", len(harfler) >= 10 and sum(h.isupper() for h in harfler) * 100 / len(harfler) > limit("buyuk_harf"))
    aninda("flood", bool(re.search(r"(.)\1{%d,}" % limit("flood"), ic)) or ic.count("\n") > 30
           or len(re.findall(r"[\u0300-\u036f]", ic)) > 30)
    aninda("scam", bool(SCAM_DESENI.search(ic))
           or any(x in ic.casefold() for x in ayar("g_yasakli", [])))
    return sonuc

@bot.listen("on_message")
async def guard_mesaj(m):
    if not m.guild or m.guild.id != SUNUCU_ID or m.author == bot.user or muaf(m.guild, m.author.id):
        return
    if isinstance(m.author, discord.Member) and yetki(m.author).manage_messages:
        return
    bulunan = ihlaller(m)
    if not bulunan:
        return
    ad = ", ".join(KORUMALAR[k][0] for k in bulunan)
    try:
        await m.delete()
        if m.webhook_id and "webhook" in bulunan:
            await (await bot.fetch_webhook(m.webhook_id)).delete(reason="Webhook spam")
        elif isinstance(m.author, discord.Member):
            await m.channel.send(f"{m.author.mention} {ad} koruması.", delete_after=5,
                                 allowed_mentions=discord.AllowedMentions(users=True))
            if sayac("tehdit", ("m", m.author.id)) >= 5:
                await m.author.timeout(datetime.timedelta(minutes=10), reason=ad)
    except discord.HTTPException:
        pass
    await guard_bildir(m.guild, f"{m.author.mention} • {ad} • {m.channel.mention}")
    if isinstance(m.author, discord.Member):  # korumaya özel ceza seçildiyse uygula
        for k in bulunan:
            if k in ayar("g_cezalar", {}):
                await cezalandir(m.guild, m.author.id, f"{KORUMALAR[k][0]} koruması", k)
                break

@bot.listen("on_raw_reaction_add")
async def guard_tepki(p):
    if (p.guild_id == SUNUCU_ID and acik_mi("tepki") and p.member and not muaf(p.member.guild, p.user_id)
            and sayac("tepki", p.user_id) > limit("tepki")):
        try:
            await bot.get_channel(p.channel_id).get_partial_message(p.message_id).remove_reaction(p.emoji, p.member)
        except (discord.HTTPException, AttributeError):
            pass

# ---------- sunucu korumaları (denetim kaydı) ----------
@bot.listen("on_guild_channel_delete")
async def guard_kanal_sakla(k):
    SILINENLER[k.id] = k

@bot.listen("on_guild_role_delete")
async def guard_rol_sakla(r):
    SILINENLER[r.id] = (r, [m.id for m in r.members])

async def geri_al(guild, k, entry):
    hedef = entry.target
    if k in ("channel_create", "role_create", "webhook_create", "emoji_create", "thread_create",
             "scheduled_event_create", "automod_rule_create"):
        if k == "webhook_create":
            hedef = next((w for w in await guild.webhooks() if w.id == entry.target.id), None)
        elif k == "channel_create":
            hedef = guild.get_channel(entry.target.id)
        elif k == "role_create":
            hedef = guild.get_role(entry.target.id)
        elif k == "emoji_create":
            hedef = discord.utils.get(guild.emojis, id=entry.target.id)
        elif k == "thread_create":
            hedef = guild.get_thread(entry.target.id)
        elif k == "scheduled_event_create":
            hedef = guild.get_scheduled_event(entry.target.id)
        else:
            hedef = await guild.fetch_automod_rule(entry.target.id)
        if hedef:
            await hedef.delete()
    elif k == "channel_delete" and (eski := SILINENLER.pop(entry.target.id, None)):
        await eski.clone(reason="Koruma: silinen kanal geri kuruldu")
    elif k == "role_delete" and (kayit := SILINENLER.pop(entry.target.id, None)):
        r, uyeler = kayit
        yeni = await guild.create_role(name=r.name, permissions=r.permissions, colour=r.colour,
                                       hoist=r.hoist, mentionable=r.mentionable)
        for uid in uyeler:
            if u := guild.get_member(uid):
                await u.add_roles(yeni)
    elif k in ("channel_update", "role_update", "guild_update"):
        nesne = guild if k == "guild_update" else (guild.get_channel(entry.target.id) if k == "channel_update"
                                                   else guild.get_role(entry.target.id))
        alanlar = ("name", "permissions", "colour", "topic", "nsfw", "slowmode_delay")
        eski = {a: v for a, v in entry.before if a in alanlar}
        if nesne and eski:
            await nesne.edit(**eski)
    elif k == "ban":
        await guild.unban(discord.Object(entry.target.id))
    elif k == "unban":
        await guild.ban(discord.Object(entry.target.id), delete_message_seconds=0)
    elif k == "bot_add":
        await guild.ban(discord.Object(entry.target.id), reason="İzinsiz bot", delete_message_seconds=0)

@bot.listen("on_audit_log_entry_create")
async def guard_denetim(entry):
    guild, yapan_id = entry.guild, entry.user_id
    if guild.id != SUNUCU_ID or not yapan_id or muaf(guild, yapan_id):
        return
    ad = entry.action.name
    ad = ad.replace("sticker_", "emoji_")
    uye = guild.get_member(getattr(entry.target, "id", 0))
    adaylar, verilen, cekilen = [], [], []
    if ad == "member_role_update":
        verilen = [guild.get_role(r.id) for r in getattr(entry.after, "roles", [])]
        cekilen = [guild.get_role(r.id) for r in getattr(entry.before, "roles", [])]
        yetkili = lambda r: r and any(getattr(r.permissions, p) for p in TEHLIKELI)
        if any(map(yetkili, verilen)):
            adaylar.append("yetkili_rol_verme")
        if cekilen:
            adaylar.append("yetkili_rol_cekme" if any(map(yetkili, cekilen)) else "rol_cekme")
    elif ad == "member_update":
        if hasattr(entry.after, "nick"):
            adaylar.append("takma_ad")
        if getattr(entry.after, "timed_out_until", None):
            adaylar.append("zaman_asimi")
    elif ad in KORUMALAR:
        adaylar.append(ad)
        if ad in ("ban", "kick"):
            u = guild.get_member(yapan_id)
            if u and u.bot:
                adaylar.insert(0, f"{ad}_kilidi")
        if ad == "role_update" and hasattr(entry.after, "permissions"):
            eski, yeni = entry.before.permissions, entry.after.permissions
            if any(getattr(yeni, p) and not getattr(eski, p) for p in TEHLIKELI):
                adaylar.insert(0, "role_yetki")
    if adaylar and acik_mi("tehdit") and sayac("tehdit", yapan_id) > limit("tehdit"):
        await cezalandir(guild, yapan_id, "Tehdit skoru aşıldı")
    for k in adaylar:
        if not acik_mi(k) or sayac(k, yapan_id) <= limit(k):
            continue
        await asyncio.sleep(1.5)  # silinen nesne önbelleğe alınsın
        try:
            if k == "yetkili_rol_verme" and uye:
                await uye.remove_roles(*[r for r in verilen if r], reason="Koruma")
            elif k in ("yetkili_rol_cekme", "rol_cekme") and uye:
                await uye.add_roles(*[r for r in cekilen if r], reason="Koruma")
            elif k == "role_yetki":
                await guild.get_role(entry.target.id).edit(permissions=entry.before.permissions)
            elif k == "takma_ad" and uye:
                await uye.edit(nick=getattr(entry.before, "nick", None))
            elif k == "zaman_asimi" and uye:
                await uye.timeout(None)
            else:
                await geri_al(guild, k.replace("_kilidi", ""), entry)
        except (discord.HTTPException, AttributeError, TypeError) as hata:
            await guard_bildir(guild, f"{KORUMALAR[k][0]}: geri alınamadı ({type(hata).__name__}).")
        await cezalandir(guild, yapan_id, f"{KORUMALAR[k][0]} koruması", k)
        break

@bot.listen("on_member_join")
async def guard_raid(u):
    if u.guild.id != SUNUCU_ID or not acik_mi("raid") or sayac("raid", "sunucu") <= limit("raid"):
        return
    try:
        await u.timeout(datetime.timedelta(hours=1), reason="Raid koruması")
        await u.guild.edit(invites_disabled=True)
    except discord.HTTPException:
        pass
    await guard_bildir(u.guild, f"Raid şüphesi: {u.mention} susturuldu, davetler kapatıldı.")

def merkez_resmi():
    acik, toplam = len(ayar("g_acik", [])), len(KORUMALAR)
    yuzde = round(acik * 100 / toplam)
    harf = next(h for esik, h in ((95, "A+"), (80, "A"), (60, "B"), (40, "C"), (20, "D"), (0, "F")) if yuzde >= esik)
    renk = (46, 204, 113) if yuzde >= 60 else (241, 196, 15) if yuzde >= 20 else (231, 76, 60)
    img = Image.new("RGBA", (1000, 480), (14, 17, 34, 255))
    ciz = ImageDraw.Draw(img)
    yaz(ciz, 30, 20, "KORUMA MERKEZİ", yazi_tipi(32), (255, 255, 255))
    ciz.rounded_rectangle((30, 80, 310, 250), 16, fill=(26, 31, 58))
    yaz(ciz, 170, 105, harf, yazi_tipi(96), renk, True)
    kutu = (350, 80, 730, 460)
    adim = 360 / toplam
    for n, k in enumerate(KORUMALAR):
        ciz.pieslice(kutu, n * adim - 90, (n + 1) * adim - 91, fill=renk if acik_mi(k) else (40, 46, 78))
    ciz.ellipse((450, 180, 630, 360), fill=(14, 17, 34))
    yaz(ciz, 540, 235, f"%{yuzde}", yazi_tipi(48), (255, 255, 255), True)
    yaz(ciz, 540, 295, f"{acik}/{toplam} açık", yazi_tipi(20), (140, 145, 170), True)
    for n, (ad, liste) in enumerate(GRUPLAR.items()):
        y, sayi = 275 + n * 62, sum(map(acik_mi, liste))
        yaz(ciz, 30, y, f"{ad}  {sayi}/{len(liste)}", yazi_tipi(18), (190, 195, 220))
        ciz.rounded_rectangle((30, y + 30, 310, y + 42), 6, fill=(40, 46, 78))
        if sayi:
            ciz.rounded_rectangle((30, y + 30, 30 + max(12, 280 * sayi // len(liste)), y + 42), 6, fill=renk)
    yaz(ciz, 760, 90, "Ceza", yazi_tipi(20), (140, 145, 170))
    ceza = {"yetki": "Yetki alma", "kick": "Atma", "ban": "Yasaklama"}[ayar("g_ceza", "yetki")]
    yaz(ciz, 760, 118, ceza, yazi_tipi(26), (255, 255, 255))
    return png_dosya(img, "merkez.png")

def grup_resmi(grup):
    liste = GRUPLAR[grup]
    img = Image.new("RGBA", (1000, 130 + 42 * len(liste)), (14, 17, 34, 255))
    ciz = ImageDraw.Draw(img)
    yaz(ciz, 30, 20, grup, yazi_tipi(32), (255, 255, 255))
    for x, ad in ((40, "KORUMA"), (620, "LİMİT"), (750, "SÜRE"), (880, "DURUM")):
        yaz(ciz, x, 80, ad, yazi_tipi(16), (140, 145, 170))
    for n, (k, v) in enumerate(liste.items()):
        y = 110 + n * 42
        ciz.rounded_rectangle((20, y, 980, y + 36), 6, fill=(26, 31, 58))
        yaz(ciz, 40, y + 7, v[0], yazi_tipi(19), (255, 255, 255))
        yaz(ciz, 620, y + 7, str(limit(k)), yazi_tipi(19), (241, 196, 15))
        yaz(ciz, 750, y + 7, f"{ayar('g_limit', {}).get(k, v[1:])[1]} sn", yazi_tipi(19), (190, 195, 220))
        yaz(ciz, 880, y + 7, "Açık" if acik_mi(k) else "Kapalı", yazi_tipi(19),
            (46, 204, 113) if acik_mi(k) else (231, 76, 60))
    return png_dosya(img, "grup.png")

@bot.listen("on_message")
async def guard_gorsel(m):
    """Resim içindeki davet ve site adreslerini yerel OCR ile arar."""
    if not m.guild or m.guild.id != SUNUCU_ID or m.author.bot or not acik_mi("resim_reklam"):
        return
    if not gorsel_ekleri(m) or muaf(m.guild, m.author.id) or yetki(m.author).manage_messages \
            or m.channel.id == ayar("k_optik") or not ocr_hazir():
        return
    try:
        for ek in gorsel_ekleri(m)[:3]:
            img = Image.open(io.BytesIO(await ek.read())).convert("L")
            metin = await asyncio.to_thread(pytesseract.image_to_string, img, lang=OCR_DIL[0])
            if LINK_DESENI.search(metin) or "discord.gg" in metin.lower().replace(" ", ""):
                await m.delete()
                return await guard_bildir(m.guild, f"{m.author.mention} • Resimde reklam • {m.channel.mention}")
    except (OSError, discord.HTTPException, pytesseract.TesseractError, Image.DecompressionBombError):
        return

CEZALAR = (("varsayilan", "Genel cezayı kullan", "Use default"), ("yetki", "Yetkilerini al", "Strip roles"),
           ("sustur", "1 saat sustur", "Timeout 1h"), ("kick", "Sunucudan at", "Kick"), ("ban", "Yasakla", "Ban"))

class KorumaPaneli(ui.LayoutView):
    """Merkez → grup → tek koruma ayarı."""
    def __init__(self, ctx):
        super().__init__(timeout=900)
        self.ctx, self.grup, self.secili = ctx, None, None
        self.ciz()

    def ekler(self):
        if self.secili:
            return []
        return [grup_resmi(self.grup) if self.grup else merkez_resmi()]

    async def interaction_check(self, i):
        if i.user.id == i.guild.owner_id or sahip(i.user.id):
            return True
        await i.response.send_message(T("Korumayı yalnızca sunucu sahibi yönetebilir.", "Only the server owner can manage this."), ephemeral=True)
        return False

    def git(self, grup=None, secili=None):
        async def fn(i):
            self.grup, self.secili = grup, secili
            await self.yenile(i)
        return fn

    async def yenile(self, i):
        kaydet()
        self.ciz()
        await i.response.edit_message(view=self, attachments=self.ekler())

    def ciz(self):
        self.clear_items()
        acik = ayar("g_acik", [])
        if self.secili:
            parca = self.ayar_sayfasi()
        elif self.grup:
            liste = GRUPLAR[self.grup]
            menu = ui.Select(placeholder=T("Ayarlamak istediğin korumayı seç", "Choose a protection"), options=[
                discord.SelectOption(label=v[0], value=k, description=T("Açık", "On") if k in acik else T("Kapalı", "Off"))
                for k, v in liste.items()])

            async def sec(i):
                await self.git(self.grup, menu.values[0])(i)

            menu.callback = sec
            parca = [ui.TextDisplay(f"## {E['yetkili']} {self.grup}"),
                     ui.MediaGallery(discord.MediaGalleryItem("attachment://grup.png")), ui.ActionRow(menu),
                     ui.ActionRow(buton(T("Bu Grubu Aç", "Enable group"), "acik", self.grup_degistir(True)),
                                  buton(T("Bu Grubu Kapat", "Disable group"), "kapali", self.grup_degistir(False)),
                                  buton(T("Geri Dön", "Back"), "geri", self.git()))]
        else:
            menu = ui.Select(placeholder=T("Koruma Merkezi", "Protection Center"),
                             options=[discord.SelectOption(label=g) for g in GRUPLAR])

            async def sec(i):
                await self.git(menu.values[0])(i)

            menu.callback = sec
            ceza = ui.Select(options=[discord.SelectOption(label=f"{T('Genel ceza', 'Default penalty')}: {T(a, b)}", value=v,
                             default=v == ayar("g_ceza", "yetki")) for v, a, b in CEZALAR[1:]])

            async def ceza_sec(i):
                D["ayar"]["g_ceza"] = ceza.values[0]
                await self.yenile(i)

            ceza.callback = ceza_sec
            log = f"<#{ayar('g_log')}>" if ayar("g_log") else T("Seçilmedi", "Not set")
            parca = [ui.TextDisplay(f"## {E['yetkili']} {self.ctx.guild.name} {T('Koruma Merkezi', 'Protection Center')}\n"
                                    f"**{len(acik)}/{len(KORUMALAR)}** {T('açık', 'enabled')} • {T('Bildirim', 'Alerts')}: {log}"),
                     ui.MediaGallery(discord.MediaGalleryItem("attachment://merkez.png")), ui.ActionRow(menu), ui.ActionRow(ceza),
                     ui.ActionRow(buton(T("Tümünü Aç", "Enable all"), "acik", self.hepsi(True)),
                                  buton(T("Tümünü Kapat", "Disable all"), "kapali", self.hepsi(False)),
                                  buton(T("Bildirim: Bu Kanal", "Alerts here"), "log", self.log_sec),
                                  buton(T("Yasaklı Site", "Blocked sites"), "ceza", self.yasakli),
                                  buton(T("Burası ne?", "Help"), "bilgi", self.yardim))]
        self.add_item(ui.Container(*parca, accent_colour=MAVI))

    def ayar_sayfasi(self):
        k = self.secili
        ad, vl, vs = KORUMALAR[k]
        acik = k in ayar("g_acik", [])
        sure = ayar("g_limit", {}).get(k, [vl, vs])[1]
        mevcut = ayar("g_cezalar", {}).get(k, "varsayilan")
        ceza = ui.Select(options=[discord.SelectOption(label=T(a, b), value=v, default=v == mevcut) for v, a, b in CEZALAR])

        async def ceza_sec(i):
            tum = D["ayar"].setdefault("g_cezalar", {})
            if ceza.values[0] == "varsayilan":
                tum.pop(k, None)
            else:
                tum[k] = ceza.values[0]
            await self.yenile(i)

        async def degistir(i):
            D["ayar"]["g_acik"] = sorted(set(ayar("g_acik", [])) ^ {k})
            await self.yenile(i)

        ceza.callback = ceza_sec
        return [ui.TextDisplay(f"## {E['yetkili']} {ad}\n**{T('Durum', 'Status')}:** {E['acik' if acik else 'kapali']} "
                    f"{T('Açık' if acik else 'Kapalı', 'On' if acik else 'Off')}\n**Limit:** {limit(k)} / {sure} "
                    f"{T('saniye', 'seconds')}\n**{T('Ceza', 'Penalty')}:**"),
                ui.ActionRow(ceza),
                ui.ActionRow(buton(T("Kapat" if acik else "Aç", "Disable" if acik else "Enable"), "kapali" if acik else "acik", degistir),
                             buton(T("Limit Ayarla", "Set limit"), "olustur", self.limit_formu),
                             buton(T("Geri Dön", "Back"), "geri", self.git(self.grup)))]

    def grup_degistir(self, ac):
        async def fn(i):
            kume, grup = set(ayar("g_acik", [])), set(GRUPLAR[self.grup])
            D["ayar"]["g_acik"] = sorted(kume | grup if ac else kume - grup)
            await self.yenile(i)
        return fn

    def hepsi(self, ac):
        async def fn(i):
            D["ayar"]["g_acik"] = sorted(KORUMALAR) if ac else []
            await self.yenile(i)
        return fn

    async def log_sec(self, i):
        D["ayar"]["g_log"] = i.channel.id
        await self.yenile(i)

    async def yardim(self, i):
        await i.response.send_message(T(
            "Menüden bir grup, sonra bir koruma seç. Her korumanın durumu, limiti ve cezası ayrı ayarlanır. "
            "Limit aşılınca ceza uygulanır. Açmadan önce güvendiklerini koruma-izin ile ekle.",
            "Pick a group, then a protection. Each has its own status, limit and penalty. "
            "Exempt trusted people with koruma-izin before enabling."), ephemeral=True)

    async def limit_formu(self, i):
        k = self.secili
        ad, vl, vs = KORUMALAR[k]

        async def uygula(it, adet, sure):
            if not adet.isdigit() or not sure.isdigit() or not 1 <= int(sure) <= 3600 or int(adet) > 500:
                return "Limit 0-500, saniye 1-3600 olmalı."
            D["ayar"].setdefault("g_limit", {})[k] = [int(adet), int(sure)]
            kaydet()
            self.ciz()
            await i.message.edit(view=self)

        await i.response.send_modal(Form("Limit", [dolu_alani("Limit", limit(k), True),
            dolu_alani(T("Saniye", "Seconds"), ayar("g_limit", {}).get(k, [vl, vs])[1], True)], uygula))

    async def yasakli(self, i):
        async def kaydet_liste(it, metin):
            D["ayar"]["g_yasakli"] = [x.strip().casefold() for x in metin.split() if len(x.strip()) >= 4][:100]
            kaydet()
            return f"{len(D['ayar']['g_yasakli'])} kayıt. Engellemek için Scam Engel korumasını aç."

        await i.response.send_modal(Form("Yasaklı Site / Kelime", [uzun_alani(
            "Her satıra bir tane (en az 4 harf)", "\n".join(ayar("g_yasakli", [])), zorunlu=False)], kaydet_liste))

@bot.command(name="koruma")
async def g_koruma(ctx):
    if ctx.author.id != ctx.guild.owner_id and not sahip(ctx.author.id):
        return await ctx.send("Korumayı yalnızca sunucu sahibi yönetebilir.")
    view = KorumaPaneli(ctx)
    await ctx.send(view=view, files=view.ekler())

@bot.command(name="koruma-izin")
async def g_izinli(ctx, hedef: typing.Union[discord.Member, discord.Role]):
    if ctx.author.id != ctx.guild.owner_id and not sahip(ctx.author.id):
        return await ctx.send("Yalnızca sunucu sahibi.")
    liste = D["ayar"].setdefault("g_izin", [])
    eklendi = hedef.id not in liste
    liste.append(hedef.id) if eklendi else liste.remove(hedef.id)
    if isinstance(hedef, discord.Role):
        roller = D["ayar"].setdefault("g_roller", [])
        roller.append(hedef.id) if eklendi else (hedef.id in roller and roller.remove(hedef.id))
    kaydet()
    await ctx.send(f"{E['onay']} {hedef.mention} {'muaf listesine eklendi' if eklendi else 'listeden çıkarıldı'}.")

def yedek_al(g):
    D["yedek"] = {"zaman": int(time.time()),
        "roller": [[r.name, r.permissions.value, r.colour.value, r.hoist] for r in g.roles
                   if not r.is_default() and not r.managed],
        "kanallar": [[c.name, str(c.type), c.category.name if c.category else None] for c in g.channels]}
    kaydet()

@bot.command(name="yedek")
async def g_yedek(ctx, islem: str = "durum"):
    g = ctx.guild
    if ctx.author.id != g.owner_id and not sahip(ctx.author.id):
        return await ctx.send("Yalnızca sunucu sahibi.")
    y = D.get("yedek")
    if islem == "al":
        yedek_al(g)
        return await ctx.send(f"{E['onay']} Yedek alındı. Her 12 saatte bir yenilenir.")
    if islem != "yukle" or not y:
        return await ctx.send(f"Son yedek: <t:{y['zaman']}:f>\nKullanım: `al` veya `yukle`" if y
                              else "Yedek yok. Kullanım: `al`")
    await ctx.send("Eksik roller ve kanallar kuruluyor...")
    sayi = 0
    for ad, izin, renk, ayri in y["roller"]:
        if not discord.utils.get(g.roles, name=ad):
            await g.create_role(name=ad, permissions=discord.Permissions(izin), colour=discord.Colour(renk), hoist=ayri)
            sayi += 1
    for ad, tur, kategori in sorted(y["kanallar"], key=lambda x: x[1] != "category"):
        if discord.utils.get(g.channels, name=ad):
            continue
        ust = discord.utils.get(g.categories, name=kategori)
        gizli = {g.default_role: discord.PermissionOverwrite(view_channel=False)}  # izinleri sen aç
        if tur == "category":
            await g.create_category(ad, overwrites=gizli)
        elif tur == "voice":
            await g.create_voice_channel(ad, category=ust, overwrites=gizli)
        else:
            await g.create_text_channel(ad, category=ust, overwrites=gizli)
        sayi += 1
    await ctx.send(f"{E['onay']} {sayi} öğe geri kuruldu. Kanallar gizli açıldı, izinlerini kontrol et.")

@tasks.loop(hours=12)
@guvenli
async def oto_yedek():
    g = bot.get_guild(SUNUCU_ID)
    y = D.get("yedek")
    # sunucu yarıdan fazla boşaldıysa (saldırı) eski yedeğin üzerine yazma
    if g and y and len(g.channels) > len(y["kanallar"]) / 2 and len(g.roles) > len(y["roller"]) / 2:
        yedek_al(g)

# ================= OTOMATİK SİSTEMLER =================
def ac_kapa(anahtar_adi):
    D["ayar"][anahtar_adi] = not ayar(anahtar_adi)
    kaydet()
    return "açıldı" if ayar(anahtar_adi) else "kapatıldı"

def durum_yazi(k):
    return f"{E['acik']} Açık" if ayar(k) else f"{E['kapali']} Kapalı"

@bot.command(name="sa-as")
@izin(manage_guild=True)
async def o_saas(ctx):
    def icerik():
        return ("Selam verenlere otomatik cevap verir.",
                [("durum", "Sistem Durumu", durum_yazi("saas"), "Açıkken \"sa\" yazanlara cevap verilir."),
                 ("bilgi", "Cevap Mesajı", ayar("saas_cevap", "Aleyküm selam, hoş geldin!")[:500],
                  "Selam verene gönderilen mesajdır.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, durum, cevap):
        D["ayar"].update(saas=durum == "ac", saas_cevap=cevap)
        kaydet()

    form = lambda: Form("Sa-As Ayarları", [
        radyo_alani("Sistem Durumu", [("ac", "Açık"), ("kapat", "Kapalı")], "ac" if ayar("saas") else "kapat"),
        uzun_alani("Cevap Mesajı", ayar("saas_cevap", "Aleyküm selam, hoş geldin!"))], baslat)
    await panel(ctx, "Sa-As Sistemi", icerik, ["saas", "saas_cevap"], form)

async def tek_rol_paneli(ctx, baslik, giris, anahtar_adi, aciklama):
    def icerik():
        return giris, [("rol", "Verilecek Rol", goster(anahtar_adi, "rol"), aciklama)], f"{E['baslat']} {BASLAT_NOTU}"

    async def baslat(i, rol):
        rol = i.guild.get_role(rol.id)
        if hata := rol_uygun(rol, i.user):
            return hata
        D["ayar"][anahtar_adi] = rol.id
        kaydet()

    form = lambda: Form(baslik, [rol_alani("Verilecek Rol", "Kapatmak için Ayarları Sıfırla butonunu kullan.")], baslat)
    await panel(ctx, baslik, icerik, [anahtar_adi], form)

@bot.command(name="oto-rol")
@izin(administrator=True)
async def o_otorol(ctx):
    await tek_rol_paneli(ctx, "Oto Rol", "Sunucuya katılanlara otomatik rol verir.", "giris_rol",
                         "Yeni üyelere verilir.")

@bot.command(name="oto-mesaj")
@izin(manage_guild=True)
async def o_otomesaj(ctx):
    def icerik():
        liste = "\n".join(f"**{k}** → {v[:60]}" for k, v in ayar("oto_mesaj", {}).items())
        return ("Belirlediğiniz mesajlara otomatik cevap verir.",
                [("bilgi", "Kayıtlı Cevaplar", "\n" + (liste[:1200] or "Yok"), "Cevabı boş bırakırsanız kayıt silinir.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, tetik, cevap):
        liste = D["ayar"].setdefault("oto_mesaj", {})
        if cevap.strip():
            liste[anahtar(tetik)] = cevap[:1500]
        else:
            liste.pop(anahtar(tetik), None)
        kaydet()

    form = lambda: Form("Oto Mesaj", [yazi_alani("Tetikleyici mesaj", "ip"),
                                      uzun_alani("Cevap", zorunlu=False)], baslat)
    await panel(ctx, "Oto Mesaj", icerik, ["oto_mesaj"], form)

class RolButon(ui.DynamicItem[ui.Button], template=r"brol:(?P<id>\d+)"):
    def __init__(self, rid, etiket="Rol"):
        super().__init__(ui.Button(label=etiket[:80], custom_id=f"brol:{rid}"))
        self.rid = rid

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(int(match["id"]), item.label)

    async def callback(self, i):
        rol = i.guild.get_role(self.rid)
        p = rol.permissions if rol else None
        if not rol or any(getattr(p, x) and not getattr(i.guild.default_role.permissions, x) for x in TEHLIKELI):
            return await i.response.send_message("Bu rol alınamaz.", ephemeral=True)
        var = rol in i.user.roles
        ok = await rol_islem(i.user, rol, not var)
        await i.response.send_message(f"{rol.name} {'alındı' if var else 'verildi'}." if ok else "Rol işlemi başarısız.",
                                      ephemeral=True)

@bot.command(name="buton-rol")
@izin(administrator=True)
async def o_butonrol(ctx):
    def icerik():
        return ("Butona basanlara rol veren bir mesaj gönderir. Başlığı, mesajı ve rolleri siz belirlersiniz.",
                [("kanal", "Mesaj Kanalı", goster("br_kanal", "kanal"), "Mesajın gönderileceği kanaldır."),
                 ("rol", "Roller", goster("br_roller", "rol"), "En fazla 10 rol seçebilirsiniz."),
                 ("bilgi", "Mesaj Başlığı", ayar("br_baslik", "Rol Seçimi")[:200], "Mesajın üstünde görünür."),
                 ("log", "Mesaj", "\n" + ayar("br_metin", "Almak veya bırakmak istediğin rolün butonuna bas.")[:600],
                  "Butonların üstündeki açıklamadır.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, kanal, roller, baslik, metin):
        kanal, view = i.guild.get_channel(kanal.id), ui.View(timeout=None)
        roller = [i.guild.get_role(x.id) for x in roller]
        for rol in roller:
            if hata := rol_uygun(rol, i.user):
                return hata
            view.add_item(RolButon(rol.id, rol.name))
        D["ayar"].update(br_kanal=kanal.id, br_roller=[x.id for x in roller], br_baslik=baslik, br_metin=metin)
        kaydet()
        await kanal.send(embed=embed(baslik, metin, "rol"), view=view)

    def form():
        roller = ui.Label(text="Roller", component=ui.RoleSelect(max_values=10))
        return Form("Buton Rol Mesajı", [kanal_alani("Mesaj Kanalı"), roller,
            dolu_alani("Mesaj Başlığı", ayar("br_baslik", "Rol Seçimi"), True),
            uzun_alani("Mesaj", ayar("br_metin", "Almak veya bırakmak istediğin rolün butonuna bas."))], baslat)

    await panel(ctx, "Buton Rol", icerik, ["br_kanal", "br_roller", "br_baslik", "br_metin"], form)

@bot.command(name="tag-rol")
@izin(administrator=True)
async def o_tagrol(ctx):
    await tek_rol_paneli(ctx, "Tag Rol", "Sunucu etiketini takan kullanıcılara rol verir.", "tag_rol",
                         "Etiketi takanlara verilir, çıkaranlardan alınır.")

async def tag_kontrol(uye):
    rol = uye.guild.get_role(ayar("tag_rol") or 0)
    bilgi = getattr(uye, "primary_guild", None)
    if not rol or uye.bot:
        return
    takili = bool(bilgi and bilgi.id == uye.guild.id and bilgi.identity_enabled)
    if takili != (rol in uye.roles):
        await rol_islem(uye, rol, takili)

@bot.listen("on_user_update")
async def o_tag_degisti(once, sonra):
    g = bot.get_guild(SUNUCU_ID)
    if g and (u := g.get_member(sonra.id)):
        await tag_kontrol(u)

@bot.command(name="giris-cikis")
@izin(administrator=True)
async def o_giriscikis(ctx):
    def icerik():
        return ("Sunucuya katılan ve ayrılanlar için resimli mesaj gönderir.\n"
                "Mesajlarda `{uye}`, `{sunucu}` ve `{sayi}` kullanabilirsiniz.",
                [("kanal", "Mesaj Kanalı", goster("gc_kanal", "kanal"), "Mesajların gönderileceği kanaldır."),
                 ("artir", "Giriş Mesajı", ayar("gc_giris", "{uye} sunucumuza katıldı.")[:500], "Katılanlar için."),
                 ("azalt", "Çıkış Mesajı", ayar("gc_cikis", "{uye} sunucudan ayrıldı.")[:500], "Ayrılanlar için."),
                 ("durum", "Görsel", f"{E['acik']} Açık" if ayar("gc_gorsel", True) else f"{E['kapali']} Kapalı",
                  "Açıkken mesajla birlikte sabit tasarımlı görsel gönderilir.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, kanal, giris, cikis, gorsel):
        D["ayar"].update(gc_kanal=kanal.id, gc_giris=giris, gc_cikis=cikis, gc_gorsel=gorsel == "ac")
        kaydet()

    form = lambda: Form("Giriş Çıkış Ayarları", [kanal_alani("Mesaj Kanalı"),
        uzun_alani("Giriş Mesajı", ayar("gc_giris", "{uye} sunucumuza katıldı.")),
        uzun_alani("Çıkış Mesajı", ayar("gc_cikis", "{uye} sunucudan ayrıldı.")),
        radyo_alani("Görsel", [("ac", "Açık"), ("kapat", "Kapalı")], "ac" if ayar("gc_gorsel", True) else "kapat")], baslat)
    await panel(ctx, "Giriş Çıkış", icerik, ["gc_kanal", "gc_giris", "gc_cikis", "gc_gorsel"], form,
                resim=lambda: hosgeldin_resmi("Yeni Üye", ctx.guild.member_count, dosya="onizleme.png"))

def hosgeldin_resmi(ad, sayi, geldi=True, avatar=None, dosya="hosgeldin.png"):
    img = Image.new("RGBA", (900, 280), (22, 25, 45, 255))
    ciz = ImageDraw.Draw(img)
    ciz.rounded_rectangle((12, 12, 888, 268), 22, outline=(0, 191, 255), width=3)
    ciz.ellipse((45, 45, 235, 235), fill=(88, 101, 242))
    if avatar:
        av = Image.open(io.BytesIO(avatar)).convert("RGBA").resize((180, 180))
        maske = Image.new("L", (180, 180), 0)
        ImageDraw.Draw(maske).ellipse((0, 0, 179, 179), fill=255)
        img.paste(av, (50, 50), maske)
    yaz(ciz, 270, 70, "HOŞ GELDİN" if geldi else "GÜLE GÜLE", yazi_tipi(50), (255, 255, 255))
    yaz(ciz, 270, 145, ad[:24], yazi_tipi(30), (0, 191, 255))
    yaz(ciz, 270, 195, f"{sayi} üye", yazi_tipi(22), (140, 145, 170))
    return png_dosya(img, dosya)

async def giris_cikis(u, geldi):
    if u.guild.id != SUNUCU_ID or not ayar("gc_kanal"):
        return
    gorsel = None
    if ayar("gc_gorsel", True):
        try:
            avatar = await u.display_avatar.replace(size=256, static_format="png").read()
        except discord.HTTPException:
            avatar = None
        gorsel = hosgeldin_resmi(u.display_name, u.guild.member_count, geldi, avatar)
    metin = ayar("gc_giris", "{uye} sunucumuza katıldı.") if geldi else ayar("gc_cikis", "{uye} sunucudan ayrıldı.")
    for k, v in (("{uye}", u.mention), ("{sunucu}", u.guild.name), ("{sayi}", str(u.guild.member_count))):
        metin = metin.replace(k, v)
    await gonder(ayar("gc_kanal"), content=metin[:2000], **({"file": gorsel} if gorsel else {}))

@bot.listen("on_member_join")
async def o_katildi(u):
    if u.guild.id != SUNUCU_ID:
        return
    if (rol := u.guild.get_role(ayar("giris_rol") or 0)) and not u.bot:
        await rol_islem(u, rol)
    await tag_kontrol(u)
    await giris_cikis(u, True)

@bot.listen("on_member_remove")
async def o_ayrildi(u):
    await giris_cikis(u, False)

@bot.listen("on_message")
async def o_mesaj(m):
    if m.author.bot or not m.guild or m.guild.id != SUNUCU_ID:
        return
    metin = anahtar(m.content)
    if ayar("saas") and metin in ("sa", "s.a", "selam", "selamün aleyküm", "selamun aleykum"):
        await m.reply(ayar("saas_cevap", "Aleyküm selam, hoş geldin!"), mention_author=False)
    elif cevap := ayar("oto_mesaj", {}).get(metin):
        await m.reply(cevap, mention_author=False)
    t = D.get("destek", {}).get(str(m.channel.id))
    if t:
        t["son"], t["son_yetkili"], t["hatirlatildi"] = int(time.time()), m.author.id != t["uye"], False

# ================= TASARIM AYARLARI =================
VARSAYILAN_RENK, VARSAYILAN_IMZA = 0x00BFFF, ALT_YAZI

def renk_uygula():
    global MAVI, RENK, ALT_YAZI
    MAVI = RENK = ayar("renk") or VARSAYILAN_RENK
    ALT_YAZI = ayar("imza") or VARSAYILAN_IMZA

renk_uygula()

@bot.command(name="tasarim-ayarlari")
@izin(administrator=True)
async def t_tasarim(ctx):
    def icerik():
        return ("Botun rengini, saat dilimini ve imzasını ayarlar.",
                [("gulen", "Embed Rengi", f"#{MAVI:06X}", "Panellerin kenar rengidir."),
                 ("sure", "Saat Dilimi", f"UTC{ayar('saat', 3):+}", "Destek saatlerinde kullanılır."),
                 ("bilgi", "İmza", ALT_YAZI, "Mesajların altında görünür.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, renk, saat, imza):
        if not re.fullmatch(r"#?[0-9a-fA-F]{6}", renk.strip()) or not re.fullmatch(r"[+-]?\d{1,2}", saat.strip()) \
                or not -12 <= int(saat) <= 14:
            return "Renk örneği: #00BFFF, saat dilimi örneği: 3"
        D["ayar"].update(renk=int(renk.strip().lstrip("#"), 16), saat=int(saat), imza=imza.strip()[:40])
        renk_uygula()
        kaydet()

    def form():
        renkler = [("#00BFFF", "Açık Mavi"), ("#3498DB", "Mavi"), ("#7C3AED", "Mor"), ("#2ECC71", "Yeşil"),
                   ("#E74C3C", "Kırmızı"), ("#E67E22", "Turuncu"), ("#F1C40F", "Sarı")]
        if f"#{MAVI:06X}" not in dict(renkler):
            renkler.append((f"#{MAVI:06X}", "Mevcut renk"))
        dilimler = [("3", "İstanbul, Türkiye (UTC+3)"), ("4", "Bakü (UTC+4)"), ("1", "Berlin (UTC+1)"),
                    ("0", "Londra (UTC+0)"), ("-5", "New York (UTC-5)")]
        if str(ayar("saat", 3)) not in dict(dilimler):
            dilimler.append((str(ayar("saat", 3)), f"UTC{ayar('saat', 3):+}"))
        return Form("Tasarım Ayarları", [
            secim_alani("Embed Rengi", [(v, a, "gulen") for v, a in renkler], f"#{MAVI:06X}"),
            secim_alani("Zaman Dilimi", [(v, a, "saat") for v, a in dilimler], str(ayar("saat", 3))),
            dolu_alani("İmza", ALT_YAZI)], baslat)

    await panel(ctx, "Tasarım Ayarları", icerik, ["renk", "saat", "imza"], form)

# ================= DESTEK EKLERİ =================
def yerel_saat():
    return datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=ayar("saat", 3))

@bot.command(name="destek-ayarlari")
@izin(administrator=True)
async def d_ayarlar(ctx):
    def icerik():
        bas, bit = ayar("t_saat", [0, 0])
        return ("Destek talebi türlerini, çalışma saatlerini ve otomasyonu ayarlar.",
                [("bilgi", "Talep Türleri", ", ".join(ayar("t_turler", []))[:600] or "Tek tür", "Virgülle ayırarak yazın."),
                 ("sure", "Çalışma Saatleri", "Sürekli açık" if bas == bit else f"{bas}:00 - {bit}:00", "Dışında uyarı yazılır."),
                 ("uyari", "Otomasyon", f"Hatırlatma: {ayar('t_hatirlat', 0)} saat, kapatma: {ayar('t_kapat', 0)} saat",
                  "0 yazılırsa kapalıdır.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, turler, saatler, hatirlat, kapat):
        bulunan = re.fullmatch(r"\s*(\d{1,2})\s*-\s*(\d{1,2})\s*", saatler)
        if not bulunan or max(int(bulunan[1]), int(bulunan[2])) > 23 or not hatirlat.isdigit() or not kapat.isdigit():
            return "Saat biçimi 10-23 olmalı, hatırlatma ve kapatma sayı olmalı."
        D["ayar"].update(t_turler=[t.strip()[:80] for t in turler.split(",") if t.strip()][:25],
                         t_saat=[int(bulunan[1]), int(bulunan[2])], t_hatirlat=int(hatirlat), t_kapat=int(kapat))
        kaydet()

    def form():
        bas, bit = ayar("t_saat", [0, 0])
        return Form("Destek Ayarları", [dolu_alani("Talep Türleri", ", ".join(ayar("t_turler", []))),
            dolu_alani("Çalışma Saatleri", f"{bas}-{bit}", True),
            dolu_alani("Hatırlatma (saat)", ayar("t_hatirlat", 0), True),
            dolu_alani("Otomatik Kapatma (saat)", ayar("t_kapat", 0), True)], baslat)

    await panel(ctx, "Destek Ayarları", icerik, ["t_turler", "t_saat", "t_hatirlat", "t_kapat"], form)

@bot.command(name="destek-istatistik")
@izin(manage_guild=True)
async def d_istat(ctx):
    k = D.get("kapanan", [])
    ort = sum(x["sure"] for x in k) // max(1, len(k)) // 60
    son = "\n".join(f"<t:{x['zaman']}:d> {x['ad']} • <@{x['uye']}>" for x in k[-10:])
    await bildir(ctx, f"Açık talep: {len(D['destek'])}\nKapanan: {len(k)}\nOrtalama süre: {ort} dakika\n\n{son}",
                 "Destek İstatistikleri")

@tasks.loop(minutes=5)
@guvenli
async def destek_otomasyon():
    g = bot.get_guild(SUNUCU_ID)
    if not g:
        return
    for kid, t in list(D.get("destek", {}).items()):
        kanal = g.get_channel(int(kid))
        if not kanal or not t.get("son_yetkili"):
            continue  # yalnızca yetkili yanıtlayıp kullanıcıyı beklerken
        gecen = (time.time() - t["son"]) / 3600
        if ayar("t_kapat", 0) and gecen >= ayar("t_kapat"):
            await destek_kapat(kanal, g.me, "Yanıt gelmediği için otomatik kapatıldı")
        elif ayar("t_hatirlat", 0) and gecen >= ayar("t_hatirlat") and not t.get("hatirlatildi"):
            t["hatirlatildi"] = True
            kaydet()
            await kanal.send(f"<@{t['uye']}> yanıtını bekliyoruz.",
                             allowed_mentions=discord.AllowedMentions(users=True))

# ================= MVP =================
@bot.command(name="mvp")
async def s_mvp(ctx, mac_no: int = None):
    toplam = {}
    for no, liste in TABLO.get("oyuncu_kill", {}).items():
        if not mac_no or no == str(mac_no):
            for ad, k in liste.items():
                toplam[ad] = toplam.get(ad, 0) + k
    if not toplam:
        return await ctx.send("MVP için optik okumayla işlenmiş maç gerekiyor.")
    ilk = sorted(toplam.items(), key=lambda x: x[1], reverse=True)[:10]
    await ctx.send(file=tablo_resmi("MVP", ["KİLL"], [(n, ad, [k]) for n, (ad, k) in enumerate(ilk, 1)]))

# ================= / KOMUTLARI =================
SLASH_MESAJLARI = set()
# yalnızca bunlar / ile de çalışır; listeye ekleme/çıkarma yapabilirsin
SLASH_SISTEMLER = ("yardım", "scrim-kurulum", "log-sistemi", "destek-sistemi", "basvuru-sistemi", "koruma",
                   "sa-as", "oto-rol", "oto-mesaj", "buton-rol", "tag-rol", "giris-cikis", "tasarim-ayarlari",
                   "destek-ayarlari", "dm-duyuru", "destek-yetki", "destek-sorular", "oynat", "dil")

def slash_olustur(komut):
    async def calistir(interaction: discord.Interaction, girdi: str = None, dosya: discord.Attachment = None):
        if interaction.guild_id != SUNUCU_ID:
            return await interaction.response.send_message("Bu bot tek sunucu için yapıldı.", ephemeral=True)
        await interaction.response.send_message(f"`/{komut.name}` {girdi or ''}"[:1900],
                                                allowed_mentions=discord.AllowedMentions.none())
        msg = await interaction.original_response()
        msg = await msg.channel.fetch_message(msg.id)
        msg.content = f"{PREFIX}{komut.name} {girdi or ''}".strip()
        msg.author = interaction.user
        msg.mentions = [u for x in re.findall(r"<@!?(\d+)>", girdi or "") if (u := interaction.guild.get_member(int(x)))]
        msg.attachments = [dosya] if dosya else []
        SLASH_MESAJLARI.add(msg.id)
        await bot.invoke(await bot.get_context(msg))
    ornek = next((k for _, _, _, l in KATEGORILER for k, _ in l if k.split()[0] == komut.name), komut.name)
    cmd = app_commands.Command(name=komut.name, description=f"Kullanım: /{ornek}"[:100], callback=calistir)
    return cmd

async def slash_kaydet():
    nesne = discord.Object(SUNUCU_ID)
    bot.tree.clear_commands(guild=nesne)
    for komut in (c for c in bot.commands if c.name in SLASH_SISTEMLER):
        bot.tree.add_command(slash_olustur(komut), guild=nesne)
    bot.tree.add_command(app_commands.ContextMenu(name="Kullanıcı Bilgi", callback=k_bilgi_menu), guild=nesne)
    try:
        await bot.tree.sync(guild=nesne)
    except discord.HTTPException as hata:
        print(f"/ komutları kaydedilemedi: {hata}")

async def k_bilgi_menu(i: discord.Interaction, uye: discord.Member):
    await i.response.send_message(embed=embed("Kullanıcı Bilgi", f"{uye.mention}\n**ID:** {uye.id}\n"
        f"**Hesap:** <t:{int(uye.created_at.timestamp())}:D>\n**Katılım:** <t:{int(uye.joined_at.timestamp())}:D>\n"
        f"**En yüksek rol:** {uye.top_role.mention}", "uye"), ephemeral=True)

# ---------- yardım menüsü ----------
KATEGORILER[0][3].extend([("koruma", "Sunucu sahibi"), ("koruma-izin @üye/@rol", "Sunucu sahibi"),
                          ("yedek al|yukle", "Sunucu sahibi")])
KATEGORILER.insert(-1, ("sifirla", "Sistemler", "Otomatik sistemler, tasarım ve destek ayarları", [
    ("sa-as", "Sunucuyu Yönet"), ("oto-rol", "Yönetici"), ("oto-mesaj", "Sunucuyu Yönet"),
    ("buton-rol", "Yönetici"), ("tag-rol", "Yönetici"), ("giris-cikis", "Yönetici"),
    ("tasarim-ayarlari", "Yönetici"), ("destek-ayarlari", "Yönetici"), ("destek-yetki", "Yönetici"), ("destek-sorular", "Yönetici"),
    ("destek-istatistik", "Sunucuyu Yönet")]))
next(x for x in KATEGORILER if x[1] == "Scrim Sistemi")[3].append(("mvp [maç]", "Scrim Bot Kullanım"))
SISTEM_KOMUTLARI.add("mvp")

# ================= DM DUYURU =================
DM_DURUM = {"calisiyor": False, "dur": False}

def dm_alicilari(guild, rol_id):
    rol = guild.get_role(rol_id) if rol_id else None
    havuz = rol.members if rol else guild.members
    kapali = set(ayar("dm_kapali", []))
    return [u for u in havuz if not u.bot and u.id not in kapali]

class DmOnay(ui.View):
    def __init__(self, sahip, rol_id, metin):
        super().__init__(timeout=900)
        self.sahip, self.rol_id, self.metin = sahip, rol_id, metin

    async def interaction_check(self, i):
        if i.user.id == self.sahip and yetki(i.user).administrator:
            return True
        await i.response.send_message("Bu duyuruyu yalnızca hazırlayan yönetici yönetebilir.", ephemeral=True)
        return False

    @ui.button(label="Gönder", style=discord.ButtonStyle.success)
    async def gonder_b(self, i, _):
        if DM_DURUM["calisiyor"]:
            return await i.response.send_message("Zaten bir duyuru gönderiliyor.", ephemeral=True)
        DM_DURUM.update(calisiyor=True, dur=False)
        self.stop()
        durdur = ui.View(timeout=None)
        b = ui.Button(label="Durdur", style=discord.ButtonStyle.danger)

        async def dur(it):
            if not yetki(it.user).administrator:
                return await it.response.send_message("Yönetici izni gerekir.", ephemeral=True)
            DM_DURUM["dur"] = True
            await it.response.send_message("Durduruluyor...", ephemeral=True)

        b.callback = dur
        durdur.add_item(b)
        await i.response.edit_message(content="Gönderim başladı...", embed=None, view=durdur)
        DM_DURUM["gorev"] = asyncio.create_task(dm_gonder(i.guild, i.message, self.rol_id, self.metin))

    @ui.button(label="Vazgeç", style=discord.ButtonStyle.secondary)
    async def vazgec(self, i, _):
        self.stop()
        await i.response.edit_message(content="Duyuru iptal edildi.", embed=None, view=None)

async def dm_gonder(guild, durum_mesaji, rol_id, metin):
    """Discord spam korumasına takılmamak için yavaş gönderir; art arda hatada durur."""
    giden = kapali = hata_serisi = 0
    liste = dm_alicilari(guild, rol_id)
    e = sunucu_karti(guild, metin)
    e.set_footer(text=f"{ALT_YAZI} • Duyuru almak istemiyorsan sunucuda {PREFIX}dm-kapat yaz")

    async def yaz_durum(baslik, gorunum=False):
        kw = {} if gorunum else {"view": None}
        try:
            await durum_mesaji.edit(content=f"{baslik}\nGiden: {giden}/{len(liste)} • DM'i kapalı: {kapali}", **kw)
        except discord.HTTPException:
            pass

    try:
        for n, uye in enumerate(liste, 1):
            if DM_DURUM["dur"] or hata_serisi >= 5:
                break
            try:
                await uye.send(embed=e)
                giden, hata_serisi = giden + 1, 0
            except discord.Forbidden:
                kapali += 1
            except discord.HTTPException as h:
                hata_serisi += 1
                print(f"DM hatası: {h}")
            if n % 25 == 0:
                await yaz_durum("Gönderiliyor...", True)
            await asyncio.sleep(2)
        sonuc = ("Durduruldu." if DM_DURUM["dur"] else
                 "Discord art arda hata verdi, güvenlik için durduruldu." if hata_serisi >= 5 else "Tamamlandı.")
        await yaz_durum(f"{E['onay']} {sonuc}")
    finally:
        DM_DURUM["calisiyor"] = False

@bot.command(name="dm-duyuru")
@izin(administrator=True)
async def dm_duyuru(ctx):
    def icerik():
        return ("Sunucu üyelerine özel mesajla duyuru gönderir. Göndermeden önce alıcı sayısı gösterilir.",
                [("uye", "Alıcılar", goster("dm_rol", "rol") if ayar("dm_rol") else "Herkes",
                  "Rol seçmezseniz tüm üyeler alır. Botlar ve dm-kapat diyenler atlanır."),
                 ("uyari", "Uyarı", "Toplu DM risklidir", "Çok kişiye veya sık gönderim Discord'un botu "
                  "kısıtlamasına yol açabilir.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, rol, metin):
        rol_id = rol[0].id if rol else None
        D["ayar"]["dm_rol"] = rol_id
        kaydet()
        sayi = len(dm_alicilari(i.guild, rol_id))
        if not sayi:
            return "Gönderilecek kimse yok."
        await i.channel.send(content=f"Bu duyuru **{sayi}** kişiye gönderilecek (yaklaşık {sayi * 2 // 60 + 1} dk).",
                             embed=sunucu_karti(i.guild, metin), view=DmOnay(i.user.id, rol_id, metin))
        return "Önizleme kanala gönderildi."

    def form():
        rol = ui.Label(text="Rol (boş = herkes)", component=ui.RoleSelect(required=False, min_values=0, max_values=1))
        coklu = Form("DM Duyuru", [rol, uzun_alani("Duyuru Metni")], None)

        async def islem(i, *degerler):
            secili, metin = degerler[0], degerler[-1]
            secili = secili if isinstance(secili, list) else ([secili] if secili else [])
            return await baslat(i, secili, metin)

        coklu.islem = islem
        return coklu

    await panel(ctx, "DM Duyuru", icerik, ["dm_rol"], form)

@bot.command(name="dm-kapat")
async def dm_kapat(ctx):
    liste = D["ayar"].setdefault("dm_kapali", [])
    uid = ctx.author.id
    kapandi = uid not in liste
    liste.append(uid) if kapandi else liste.remove(uid)
    kaydet()
    await ctx.send(f"{E['onay']} DM duyuruları {'kapatıldı' if kapandi else 'yeniden açıldı'}.")

KATEGORILER.insert(-1, ("gonder", "DM Duyuru", "Üyelere özel mesajla duyuru", [
    ("dm-duyuru", "Yönetici"), ("dm-kapat", "Herkes")]))

# ================= TABLO AYARLARI / TATİL =================
@bot.command(name="tablo-ayarlari", aliases=["tablo-ayarları"])
async def s_tablo_ayar(ctx):
    boyutlar = [("18", "Küçük"), ("22", "Normal"), ("26", "Büyük")]

    def icerik():
        return ("Slot ve sonuç tablolarının yazı görünümünü ayarlar.",
                [("kalem", "Yazı Tipi", dict(FONTLAR)[ayar("tb_font", "DejaVuSans")], "Takım adlarının yazı tipi."),
                 ("kalem", "Yazı Boyutu", dict(boyutlar)[str(ayar("tb_boyut", 22))], "Satırlardaki yazı büyüklüğü."),
                 ("kalem", "Kalın Yazı", "Açık" if ayar("tb_kalin", True) else "Kapalı", "Bold görünüm."),
                 ("gulen", "Vurgu Rengi", f"#{ayar('tb_renk', 0x00BFFF):06X}", "Sıra numaralarının rengi.")],
                f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, tip, boyut, kalin, renk):
        if not re.fullmatch(r"#?[0-9a-fA-F]{6}", renk.strip()):
            return "Renk örneği: #00BFFF"
        D["ayar"].update(tb_font=tip, tb_boyut=int(boyut), tb_kalin=kalin == "evet", tb_renk=int(renk.strip().lstrip("#"), 16))
        kaydet()

    form = lambda: Form("Tablo Ayarları", [
        radyo_alani("Yazı Tipi", FONTLAR, ayar("tb_font", "DejaVuSans")),
        radyo_alani("Yazı Boyutu", boyutlar, str(ayar("tb_boyut", 22))),
        radyo_alani("Kalın Yazı", [("evet", "Açık"), ("hayir", "Kapalı")], "evet" if ayar("tb_kalin", True) else "hayir"),
        dolu_alani("Vurgu Rengi", f"#{ayar('tb_renk', 0x00BFFF):06X}", True)], baslat)
    await panel(ctx, "Tablo Ayarları", icerik, ["tb_font", "tb_boyut", "tb_kalin", "tb_renk"], form)

@bot.command(name="destek-tatil")
@izin(administrator=True)
async def d_tatil(ctx):
    D["ayar"]["t_tatil"] = not ayar("t_tatil")
    kaydet()
    await ctx.send(f"{E['onay']} Tatil modu {'açıldı: yeni destek talebi açılamaz' if ayar('t_tatil') else 'kapatıldı'}.")

KATEGORILER.insert(-1, ("saat", "Ek Ayarlar", "Tablo görünümü ve tatil modu", [
    ("tablo-ayarlari", "Scrim Bot Kullanım"), ("destek-tatil", "Yönetici")]))
SISTEM_KOMUTLARI.add("tablo-ayarlari")

# ================= BİLGİ KARTLARI =================
ROZETLER = {"staff": "Discord Personeli", "partner": "Partner", "hypesquad": "HypeSquad Etkinlikleri",
            "bug_hunter": "Bug Hunter", "hypesquad_bravery": "HypeSquad Bravery",
            "hypesquad_brilliance": "HypeSquad Brilliance", "hypesquad_balance": "HypeSquad Balance",
            "early_supporter": "Erken Destekçi", "active_developer": "Aktif Geliştirici",
            "verified_bot_developer": "Onaylı Bot Geliştiricisi"}

def gecen(t):
    s = int((discord.utils.utcnow() - t).total_seconds())
    for bolen, ad, alt, alt_ad in ((31536000, "yıl", 2592000, "ay"), (2592000, "ay", 86400, "gün"),
                                   (86400, "gün", 3600, "saat"), (3600, "saat", 60, "dakika")):
        if s >= bolen:
            return f"{s // bolen} {ad} {s % bolen // alt} {alt_ad} önce"
    return f"{max(1, s // 60)} dakika önce"

def gun(t):
    return f"{t.day} {AYLAR[t.month - 1]} {t.year}"

def ad_(x, sozluk):
    return sozluk.get(getattr(x, "name", ""), getattr(x, "name", "Bilinmiyor"))

class BilgiKarti(ui.LayoutView):
    """sayfalar: {ad: [(metin, küçük resim veya None)]}; alttaki menüden sayfa değişir."""
    def __init__(self, sahip_id, sayfalar):
        super().__init__(timeout=600)
        self.sahip, self.sayfalar = sahip_id, sayfalar
        self.ciz("Genel Bakış")

    def ciz(self, secili):
        self.clear_items()
        parca = []
        for metin, resim in self.sayfalar[secili]:
            if parca:
                parca.append(ui.Separator())
            metin = metin[:3000]
            parca.append(ui.Section(ui.TextDisplay(metin), accessory=ui.Thumbnail(resim)) if resim
                         else ui.TextDisplay(metin))
        menu = ui.Select(options=[discord.SelectOption(label=a, default=a == secili) for a in self.sayfalar])

        async def sec(i):
            if i.user.id != self.sahip:
                return await i.response.send_message("Kendi kartın için komutu yaz.", ephemeral=True)
            self.ciz(menu.values[0])
            await i.response.edit_message(view=self, allowed_mentions=discord.AllowedMentions.none())

        menu.callback = sec
        self.add_item(ui.Container(*parca, ui.Separator(), ui.ActionRow(menu), accent_colour=MAVI))

@bot.command(name="kullanici", aliases=["kb"])
async def k_kullanici(ctx, uye: discord.Member = None):
    u, g = uye or ctx.author, ctx.guild
    try:
        renk = (await bot.fetch_user(u.id)).accent_colour
    except (discord.HTTPException, AttributeError):
        renk = None
    bayraklar = getattr(u, "public_flags", None)
    rozet = ", ".join(ad_(f, ROZETLER) for f in bayraklar.all()) if bayraklar else ""
    etiket = getattr(getattr(u, "primary_guild", None), "tag", None)
    sira = 1 + sum(1 for m in g.members if m.joined_at and u.joined_at and m.joined_at < u.joined_at)
    p = yetki(u)
    seviye = ("👑 Sunucu sahibi" if u.id == g.owner_id else "Yönetici" if p.administrator
              else "Moderatör" if p.manage_messages or p.kick_members else "Üye")
    roller = " ".join(r.mention for r in reversed(u.roles[1:]))[:2800] or "Yok"
    izinler = ", ".join(TEHLIKELI[k] for k, v in u.guild_permissions if v and k in TEHLIKELI) or "Yönetim izni yok"
    hesap = (f"### {E['uye']} {u.mention} Hesap Bilgileri\n**Kullanıcı Adı:** @{u.name}\n"
             f"**Kullanıcı ID'si:** `{u.id}`\n**Görünen Ad:** {u.display_name}\n"
             f"**Oluşturulma Tarihi:** {gun(u.created_at)} ({gecen(u.created_at)})\n"
             f"**Rozetler:** {rozet or 'Yok'}\n**Sunucu Etiketi:** {etiket or 'Yok'}\n"
             f"**Profil Rengi:** {f'`{renk}`' if renk else 'Yok'}")
    durum = (f"### {E['yetkili']} Sunucudaki Durumu\n**Katılma Tarihi:** {gun(u.joined_at)} ({gecen(u.joined_at)})\n"
             f"**Katılım Sırası:** {sira}. üye (toplam {g.member_count} üye)\n**Yetki Seviyesi:** {seviye}")
    avatar = u.display_avatar.url
    await ctx.send(view=BilgiKarti(ctx.author.id, {
        "Genel Bakış": [(hesap, avatar), (durum, sunucu_resmi(g))],
        "Roller": [(f"### Roller ({len(u.roles) - 1})\n{roller}", avatar)],
        "İzinler": [(f"### Yönetim İzinleri\n{izinler}", avatar)],
        "Avatar": [(f"### Avatar\n[Tam boyutta aç]({avatar})", avatar)]}),
        allowed_mentions=discord.AllowedMentions.none())

@bot.command(name="sunucu", aliases=["sb"])
async def k_sunucu(ctx):
    g = ctx.guild
    botlar = sum(1 for m in g.members if m.bot)
    sahibi = g.get_member(g.owner_id)
    hareketli = sum(1 for x in g.emojis if x.animated)
    bilgi = (f"### {E['yetkili']} {g.name} Sunucu Bilgileri\n**Sunucu Sahibi:** <@{g.owner_id}> "
             f"(`{sahibi.name if sahibi else '?'}`)\n**Kuruluş Tarihi:** {gun(g.created_at)} ({gecen(g.created_at)})\n"
             f"**Sunucu Dili:** {getattr(g, 'preferred_locale', 'Bilinmiyor')}\n"
             f"**Takviye:** {g.premium_subscription_count} takviye (Seviye {getattr(g, 'premium_tier', 0)})")
    envanter = (f"### 📦 Sunucu Envanteri\n**Toplam Kanal:** {len(g.channels)} | # {len(g.text_channels)} "
                f"🔊 {len(g.voice_channels)} 📁 {len(g.categories)}\n**Toplam Üye:** {g.member_count} | "
                f"👤 {g.member_count - botlar} 🤖 {botlar}\n**Toplam Emoji:** {len(g.emojis)} | "
                f"😉 {len(g.emojis) - hareketli} 😜 {hareketli}\n**Roller:** {len(g.roles)}")
    guvenlik = ("### 🛡️ Güvenlik Ayarları\n**Doğrulama:** " + ad_(getattr(g, "verification_level", None),
                {"none": "Yok", "low": "Düşük", "medium": "Orta", "high": "Yüksek", "highest": "En yüksek"})
                + "\n**İçerik Filtresi:** " + ad_(getattr(g, "explicit_content_filter", None),
                {"disabled": "Kapalı", "no_role": "Rolsüz üyeler", "all_members": "Tüm üyeler"})
                + f"\n**Yetkili 2FA:** {'Zorunlu' if getattr(getattr(g, 'mfa_level', None), 'value', 0) else 'Zorunlu değil'}"
                + "\n**NSFW Seviyesi:** " + ad_(getattr(g, "nsfw_level", None), {"default": "Varsayılan",
                "explicit": "Müstehcen", "safe": "Güvenli", "age_restricted": "Yaş sınırlı"})
                + "\n**Bildirimler:** " + ad_(getattr(g, "default_notifications", None),
                {"all_messages": "Tüm mesajlar", "only_mentions": "Yalnızca etiketler"}))
    resim = sunucu_resmi(g)
    await ctx.send(view=BilgiKarti(ctx.author.id, {
        "Genel Bakış": [(bilgi, resim), (envanter, None), (guvenlik, None)],
        "Roller": [("### Roller\n" + (" ".join(r.mention for r in reversed(g.roles[1:]))[:2800] or "Yok"), resim)],
        "Emojiler": [("### Emojiler\n" + (" ".join(str(x) for x in g.emojis[:60]) or "Yok"), resim)],
        "Kanallar": [("### Kanallar\n" + (" ".join(c.mention for c in g.channels)[:2800] or "Yok"), resim)]}),
        allowed_mentions=discord.AllowedMentions.none())

@bot.command(name="kanallar")
async def k_kanallar(ctx):
    g = ctx.guild
    tur = lambda ad: sum(1 for c in g.channels if getattr(c.type, "name", c.type) == ad)
    ozel = lambda k: k.mention if k else "Yok"
    sayilar = (f"### 🔢 {g.name} Kanallar\n**Toplam Kanal:** {len(g.channels)}\n**Kategori:** {len(g.categories)}\n"
               f"**Metin Kanalı:** {tur('text')}\n**Ses Kanalı:** {tur('voice')}\n**Sahne Kanalı:** {tur('stage_voice')}\n"
               f"**Duyuru Kanalı:** {tur('news')}\n**Forum Kanalı:** {tur('forum')}\n**Medya Kanalı:** {tur('media')}\n"
               f"**Açık Alt Başlık:** {len(getattr(g, 'threads', []))}")
    ozeller = (f"### ⭐ Özel Kanallar\n**Sistem Kanalı:** {ozel(g.system_channel)}\n"
               f"**Kurallar Kanalı:** {ozel(g.rules_channel)}\n"
               f"**Topluluk Güncellemeleri:** {ozel(getattr(g, 'public_updates_channel', None))}\n"
               f"**AFK Kanalı:** {ozel(g.afk_channel)}")
    liste = " ".join(c.mention for c in g.channels)[:2800] or "Yok"
    await ctx.send(view=BilgiKarti(ctx.author.id, {
        "Genel Bakış": [(sayilar, sunucu_resmi(g)), (ozeller, None)],
        f"Kanallar ({len(g.channels)})": [("### Kanallar\n" + liste, None)]}),
        allowed_mentions=discord.AllowedMentions.none())

# ---------- Destek: talep açma, yetkiler, sorular, döküm ----------
def destek_yetkilisi(uye, islem=None):
    """islem: None (görme), 'kapat', 'ekle', 'ses'. Ana yetkili rolü hepsini yapabilir."""
    if yetki(uye).administrator:
        return True
    ek = ayar("t_izin", {})
    return any(r.id == ayar("t_yetkili") or (str(r.id) in ek and (islem is None or islem in ek[str(r.id)]))
               for r in uye.roles)

def destek_acik(guild, uid):
    return any(t["uye"] == uid and guild.get_channel(int(k)) for k, t in D["destek"].items())

async def destek_olustur(it, cevaplar):
    """cevaplar: [(soru, cevap)]"""
    uid = it.user.id
    async with DESTEK_KILIDI:
        if destek_acik(it.guild, uid):
            return "Zaten açık bir destek talebin var."
        g, rol = it.guild, it.guild.get_role(ayar("t_yetkili", 0))
        izin_ = discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True)
        izinler = {g.default_role: discord.PermissionOverwrite(view_channel=False), g.me: izin_, it.user: izin_}
        for rid in [ayar("t_yetkili", 0), *map(int, ayar("t_izin", {}))]:
            if r := g.get_role(rid):
                izinler[r] = izin_
        kategori = g.get_channel(ayar("t_kategori", 0))
        if not kategori:
            kategori = await g.create_category("Destek Talepleri")
            D["ayar"]["t_kategori"] = kategori.id
        kanal = await g.create_text_channel(f"destek-{it.user.name}"[:90], category=kategori, overwrites=izinler)
        D["destek"][str(kanal.id)] = {"uye": uid, "zaman": int(time.time())}
        kaydet()
    govde = "\n".join(f"{s}: {c}" for s, c in cevaplar).replace("```", "ʼʼʼ")[:3000]
    e = discord.Embed(title="🎫 Destek Talebi", color=0x9ACD32, description=
        f"```yaml\nOluşturan: {it.user.name} ({uid})\nAçılış Tarihi: {tarih_yazi(int(time.time()))}\n"
        f"Öncelik: Normal\n{govde}\n```")
    e.set_thumbnail(url=it.user.display_avatar.url)
    e.set_image(url="attachment://destek.png")
    msg = await kanal.send(content=f"{it.user.mention} {rol.mention if rol else ''}", embed=e,
                           file=destek_resmi(), view=DestekIslem(),
                           allowed_mentions=discord.AllowedMentions(users=True, roles=True))
    try:
        await msg.pin()
    except discord.HTTPException:
        pass
    bas, bit = ayar("t_saat", [0, 0])
    saat = yerel_saat().hour
    if bas != bit and not (bas <= saat < bit if bas < bit else saat >= bas or saat < bit):
        await kanal.send(f"Çalışma saatlerimiz {bas}:00 - {bit}:00. Dönüş gecikebilir.")
    return f"{E['onay']} Destek talebin açıldı: {kanal.mention}"

def soru_formu(tur):
    sorular = ayar("t_sorular", {}).get(tur) or ["Açıklama"]
    alanlar = [ui.Label(text=s[:45], component=ui.TextInput(style=discord.TextStyle.paragraph, max_length=500))
               for s in sorular[:4]]

    async def gonderildi(it, *cevaplar):
        return await destek_olustur(it, ([("Tür", tur)] if tur else []) + list(zip(sorular, cevaplar)))

    return Form("Destek Talebi", alanlar, gonderildi)

class DestekAc(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Destek Talebi Oluştur", emoji="🎫", style=discord.ButtonStyle.secondary,
               custom_id="destek:ac")
    async def ac(self, i, _):
        uid = i.user.id
        if ayar("t_tatil"):
            return await i.response.send_message("Destek ekibi tatilde; şu an yeni talep açılamıyor.", ephemeral=True)
        if uid in ayar("t_kara", []):
            return await i.response.send_message("Destek talebi açman engellenmiş.", ephemeral=True)
        if destek_acik(i.guild, uid):
            return await i.response.send_message("Zaten açık bir destek talebin var.", ephemeral=True)
        turler = ayar("t_turler", [])
        if not turler:
            return await i.response.send_modal(soru_formu(None))
        menu, view = ui.Select(placeholder="Talep türünü seç",
                               options=[discord.SelectOption(label=t[:100]) for t in turler]), ui.View(timeout=120)

        async def secildi(it):
            await it.response.send_modal(soru_formu(menu.values[0]))

        menu.callback = secildi
        view.add_item(menu)
        await i.response.send_message(view=view, ephemeral=True)

def dokum_html(baslik, mesajlar):
    k = lambda x: html.escape(str(x or ""), quote=True)
    satir = []
    for m in mesajlar:
        ek = ""
        for a in m.attachments:
            url = k(getattr(a, "url", ""))
            ek += (f"<img class=ek src='{url}'>" if a.filename.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp"))
                   else f"<a href='{url}'>{k(a.filename)}</a>")
        for e in m.embeds:
            alanlar = "".join(f"<p><b>{k(f.name)}</b><br>{k(f.value)}</p>" for f in getattr(e, "fields", []))
            ek += f"<div class=em><b>{k(e.title)}</b><div class=t>{k(e.description)}</div>{alanlar}</div>"
        butonlar = [c for satir_ in getattr(m, "components", []) for c in getattr(satir_, "children", [])]
        ek += "".join(f"<span class=bt>{k(c.label)}</span>" for c in butonlar if getattr(c, "label", None))
        satir.append(f"<div class=m><img class=av src='{k(m.author.display_avatar.url)}'><div><b>{k(m.author.name)}</b> "
                     f"<small>{m.created_at:%d.%m.%Y %H:%M} UTC</small><div class=t>{k(m.content)}</div>{ek}</div></div>")
    return ("<!doctype html><html lang=tr><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            f"<title>{k(baslik)}</title><style>body{{background:#313338;color:#dbdee1;font:15px/1.5 sans-serif;margin:16px}}"
            ".m{display:flex;gap:12px;margin:16px 0}.av{width:40px;height:40px;border-radius:50%}small{color:#949ba4}"
            ".t{white-space:pre-wrap;overflow-wrap:anywhere}.em{background:#2b2d31;border-left:4px solid #5865f2;"
            "border-radius:6px;padding:10px;margin-top:6px}.ek{max-width:100%;display:block;margin-top:6px}"
            ".bt{display:inline-block;background:#4e5058;border-radius:6px;padding:4px 10px;margin:6px 6px 0 0}a{color:#00a8fc}"
            f"</style><h2># {k(baslik)}</h2>" + "".join(satir) + "</html>")

@bot.command(name="destek-yetki")
@izin(administrator=True)
async def d_yetki(ctx):
    adlar = {"kapat": "Talebi kapatma", "ekle": "Kullanıcı ekleme", "ses": "Sesli destek"}

    def icerik():
        liste = "\n".join(f"<@&{r}>: {', '.join(['Görme', *(adlar[x] for x in v)])}" for r, v in ayar("t_izin", {}).items())
        return ("Ek yetkili rollerine ayrı ayrı izin verir.",
                [("rol", "Ek Yetkili Rolleri", "\n" + (liste[:1200] or "Yok"),
                  "Hiç izin ve Kaldır seçilirse rol listeden çıkar.")], f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, rol, islem, durum):
        liste = D["ayar"].setdefault("t_izin", {})
        if durum == "sil":
            liste.pop(str(rol.id), None)
        else:
            liste[str(rol.id)] = [islem] if isinstance(islem, str) else list(islem)
        kaydet()

    def form():
        secim = ui.Label(text="İzinler (görme her zaman açık)", component=ui.Select(
            min_values=0, max_values=3, required=False,
            options=[discord.SelectOption(label=a, value=k) for k, a in adlar.items()]))
        secim.component.cok = True
        return Form("Destek Yetkisi", [rol_alani("Rol"), secim,
                                       radyo_alani("İşlem", [("kaydet", "Kaydet"), ("sil", "Kaldır")])], baslat)

    await panel(ctx, "Destek Yetkileri", icerik, ["t_izin"], form)

@bot.command(name="destek-sorular")
@izin(administrator=True)
async def d_sorular(ctx):
    def icerik():
        liste = "\n".join(f"**{t}:** {' / '.join(s)}" for t, s in ayar("t_sorular", {}).items())
        return ("Her talep türüne kendi sorularını tanımlar.",
                [("bilgi", "Tanımlı Sorular", "\n" + (liste[:1500] or "Yok (yalnızca Açıklama sorulur)"),
                  "Soruları boş bırakırsanız türün soruları silinir.")], f"{E['baslat']} {BASLAT_NOTU}")

    async def baslat(i, tur, sorular):
        tur = tur.strip()[:80]
        liste = [s.strip()[:45] for s in sorular.splitlines() if s.strip()][:4]
        turler = D["ayar"].setdefault("t_turler", [])
        if tur not in turler:
            if len(turler) >= 25:
                return "En fazla 25 tür tanımlanabilir."
            turler.append(tur)
        tum = D["ayar"].setdefault("t_sorular", {})
        tum[tur] = liste if liste else tum.pop(tur, None) and None
        if not liste:
            tum.pop(tur, None)
        kaydet()

    form = lambda: Form("Destek Soruları", [yazi_alani("Talep türü", "Şikayet"),
        uzun_alani("Sorular (her satıra bir, en fazla 4)", zorunlu=False)], baslat)
    await panel(ctx, "Destek Soruları", icerik, ["t_sorular"], form)

# ================= DİL =================
def T(tr, en):
    """Sunucu diline göre metin (yardım, müzik ve koruma ekranları)."""
    return en if ayar("dil") == "en" else tr

# ================= MÜZİK =================
FILTRELER = {"yok": ("Filtre yok", ""), "bassboost": ("Bass Boost", "bass=g=12"),
    "nightcore": ("Nightcore", "asetrate=48000*1.25,aresample=48000"),
    "vaporwave": ("Vaporwave", "asetrate=48000*0.8,aresample=48000"), "8d": ("8D", "apulsator=hz=0.09"),
    "karaoke": ("Karaoke", "stereotools=mlev=0.03"), "tremolo": ("Tremolo", "tremolo=f=6:d=0.7"),
    "denge": ("Ses dengeleme", "loudnorm"), "sessizlik": ("Sessizlik kırpma",
    "silenceremove=start_periods=1:start_threshold=-50dB:stop_periods=-1:stop_duration=1:stop_threshold=-50dB")}
IZINLI_SITELER = ("youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com", "youtu.be", "open.spotify.com")
CALARLAR = {}
MUZIK_KILIDI = asyncio.Lock()

class Calar:
    def __init__(self, kanal):
        self.kanal, self.kuyruk, self.su_an, self.mesaj = kanal, [], None, None
        self.ses, self.filtre, self.dongu, self.otomatik = 1.0, "yok", "kapali", False
        self.basla, self.gecen, self.yeniden, self.calinanlar = 0, 0, False, []
        self.hata_serisi = 0

    def konum(self):
        return int(self.gecen + (time.time() - self.basla if self.basla else 0))

def ytdl_al(sorgu):
    """Yalnızca izinli sitelerden veya YouTube aramasından bilgi alır (engelleyici, ayrı iş parçacığında çalışır)."""
    import yt_dlp
    secenek = {"format": "bestaudio/best", "noplaylist": True, "quiet": True, "no_warnings": True,
               "default_search": "ytsearch1", "socket_timeout": 20}
    with yt_dlp.YoutubeDL(secenek) as y:
        bilgi = y.extract_info(sorgu, download=False)
    if "entries" in bilgi:
        bilgi = next((x for x in bilgi["entries"] if x), None)
    if not bilgi:
        raise ValueError("Sonuç yok")
    return {"ad": str(bilgi.get("title", "?"))[:150], "sanatci": str(bilgi.get("uploader") or "")[:60],
            "sure": int(bilgi.get("duration") or 0), "akis": bilgi["url"], "resim": bilgi.get("thumbnail"),
            "sayfa": bilgi.get("webpage_url", ""), "basliklar": bilgi.get("http_headers", {})}

async def parca_bul(sorgu, isteyen):
    sorgu = sorgu.strip().strip("<>")
    if re.match(r"^\w+://", sorgu):
        adres = urllib.parse.urlparse(sorgu)
        if adres.scheme not in ("http", "https") or adres.hostname not in IZINLI_SITELER:
            raise ValueError(T("Yalnızca YouTube ve Spotify bağlantıları desteklenir.", "Only YouTube and Spotify links are supported."))
        if adres.hostname == "open.spotify.com":  # Spotify'dan ses alınamaz: adı alınıp YouTube'da aranır
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as o:
                async with o.get("https://open.spotify.com/oembed", params={"url": sorgu}) as y:
                    if y.status != 200 or "/track/" not in sorgu:
                        raise ValueError(T("Spotify'da yalnızca tek şarkı bağlantısı desteklenir.", "Only Spotify track links are supported."))
                    sorgu = (await y.json())["title"]
    else:
        sorgu = f"ytsearch1:{sorgu[:200]}"
    parca = await asyncio.to_thread(ytdl_al, sorgu)
    parca["isteyen"], parca["alindi"] = isteyen, time.time()
    return parca

def ses_kaynagi(c, konum=0):
    bas = "".join(f"{k}: {v}\r\n" for k, v in c.su_an.get("basliklar", {}).items() if "\n" not in str(v))
    once = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5" + (f" -ss {konum}" if konum else "")
    if bas:
        once += " -headers " + shlex.quote(bas)
    filtre = FILTRELER[c.filtre][1]
    secenek = "-vn" + (f" -af {shlex.quote(filtre)}" if filtre else "")
    return discord.PCMVolumeTransformer(discord.FFmpegPCMAudio(c.su_an["akis"], before_options=once, options=secenek), c.ses)

def sure_kisa(s):
    return f"{s // 60}:{s % 60:02d}"

async def muzik_resmi(c):
    img = Image.new("RGBA", (900, 340), (28, 18, 26, 255))
    ciz = ImageDraw.Draw(img)
    try:
        if str(c.su_an["resim"]).startswith("https://"):
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as o:
                async with o.get(c.su_an["resim"]) as y:
                    kapak = Image.open(io.BytesIO(await y.read())).convert("RGBA")
            k = min(kapak.size)
            kapak = kapak.crop(((kapak.width - k) // 2, (kapak.height - k) // 2,
                                (kapak.width + k) // 2, (kapak.height + k) // 2)).resize((270, 270))
            img.paste(kapak, (35, 35))
    except (OSError, aiohttp.ClientError, asyncio.TimeoutError, Image.DecompressionBombError):
        ciz.rectangle((35, 35, 305, 305), fill=(60, 40, 60))
    p, sure = c.konum(), c.su_an["sure"]
    yaz(ciz, 340, 45, T("ŞU AN ÇALIYOR", "NOW PLAYING"), yazi_tipi(20), (255, 90, 100))
    yaz(ciz, 340, 85, c.su_an["ad"][:34], yazi_tipi(32), (255, 255, 255))
    yaz(ciz, 340, 135, c.su_an["sanatci"][:40], yazi_tipi(22), (190, 185, 200))
    ciz.rounded_rectangle((340, 200, 860, 210), 5, fill=(80, 70, 85))
    if sure:
        ciz.rounded_rectangle((340, 200, 340 + max(10, 520 * min(p, sure) // sure), 210), 5, fill=(255, 90, 100))
    yaz(ciz, 340, 225, sure_kisa(p), yazi_tipi(18), (255, 255, 255))
    yaz(ciz, 800, 225, sure_kisa(sure), yazi_tipi(18), (255, 255, 255))
    yaz(ciz, 340, 270, f"%{round(c.ses * 100)} • {FILTRELER[c.filtre][0]} • {T('Döngü', 'Loop')}: {c.dongu}",
        yazi_tipi(20), (170, 160, 180))
    return png_dosya(img, "muzik.png")

def muzik_yetkisi(uye, guild):
    vc = guild.voice_client
    return yetki(uye).administrator or bool(vc and uye.voice and uye.voice.channel == vc.channel)

def filtre_ayarla(guild, ad):
    """Filtre veya ses değişince şarkı kaldığı yerden sürer."""
    c, vc = CALARLAR.get(guild.id), guild.voice_client
    c.filtre = ad
    if vc and c.su_an and (vc.is_playing() or vc.is_paused()):
        c.gecen, c.basla, c.yeniden = c.konum(), 0, True
        vc.stop()

class MuzikPaneli(ui.LayoutView):
    def __init__(self, guild):
        super().__init__(timeout=None)
        self.guild = guild
        menu = ui.Select(placeholder="🎵 " + T("Müzik Kontrol Paneli", "Music Control Panel"), options=[
            discord.SelectOption(label=f"Filtre: {v[0]}", value=f"f:{k}") for k, v in FILTRELER.items()]
            + [discord.SelectOption(label=T(a, b), value=v) for a, b, v in (
                ("Döngü aç/kapat", "Toggle loop", "dongu"), ("Otomatik oynatma aç/kapat", "Toggle autoplay", "oto"),
                ("Ses +10", "Volume +10", "s+"), ("Ses -10", "Volume -10", "s-"))])

        async def sec(i):
            d, c = menu.values[0], CALARLAR.get(i.guild.id)
            if d.startswith("f:"):
                filtre_ayarla(i.guild, d[2:])
            elif d == "dongu":
                c.dongu = {"kapali": "parca", "parca": "kuyruk", "kuyruk": "kapali"}[c.dongu]
            elif d == "oto":
                c.otomatik = not c.otomatik
            else:
                c.ses = min(1.0, max(0.0, c.ses + (0.1 if d == "s+" else -0.1)))
                if i.guild.voice_client and i.guild.voice_client.source:
                    i.guild.voice_client.source.volume = c.ses
            await i.response.send_message(f"{E['onay']} {T('Uygulandı', 'Done')}. {T('Döngü', 'Loop')}: {c.dongu}, "
                                          f"{T('otomatik', 'autoplay')}: {c.otomatik}", ephemeral=True)

        async def duraklat(i):
            vc, c = i.guild.voice_client, CALARLAR.get(i.guild.id)
            if vc.is_paused():
                vc.resume()
                c.basla = time.time()
            else:
                c.gecen, c.basla = c.konum(), 0
                vc.pause()
            await i.response.send_message(T("Duraklatıldı." if vc.is_paused() else "Devam ediyor.",
                                            "Paused." if vc.is_paused() else "Resumed."), ephemeral=True)

        async def kapat(i):
            await i.response.defer()
            await muzik_kapat(i.guild)

        async def atla(i):
            CALARLAR[i.guild.id].dongu, CALARLAR[i.guild.id].basla = "kapali", 0
            i.guild.voice_client.stop()
            await i.response.send_message(T("Atlandı.", "Skipped."), ephemeral=True)

        menu.callback = sec
        self.add_item(ui.Container(
            ui.MediaGallery(discord.MediaGalleryItem("attachment://muzik.png")), ui.ActionRow(menu),
            ui.ActionRow(buton(T("Müziği Duraklat", "Pause"), "sure", duraklat),
                         buton(T("Müziği Kapat", "Stop"), "red", kapat),
                         buton(T("Müziği Atla", "Skip"), "ileri", atla)), accent_colour=0xED4245))

    async def interaction_check(self, i):
        if i.guild.voice_client and CALARLAR.get(i.guild.id) and muzik_yetkisi(i.user, i.guild):
            return True
        await i.response.send_message(T("Botla aynı ses kanalında olmalısın.", "Join the bot's voice channel first."), ephemeral=True)
        return False

async def muzik_kapat(guild):
    c = CALARLAR.pop(guild.id, None)
    if guild.voice_client:
        await guild.voice_client.disconnect(force=True)
    if c and c.mesaj:
        try:
            await c.mesaj.delete()
        except discord.HTTPException:
            pass

async def siradaki(guild):
    async with MUZIK_KILIDI:
        await _siradaki(guild)

async def adresi_tazele(parca):
    """YouTube ses adresleri birkaç saat sonra geçersiz olur."""
    if time.time() - parca.get("alindi", 0) > 3600 and parca.get("sayfa", "").startswith("https://"):
        try:
            parca.update(await parca_bul(parca["sayfa"], parca["isteyen"]))
        except Exception as hata:
            print("Adres yenilenemedi:", hata)

async def _siradaki(guild):
    c, vc = CALARLAR.get(guild.id), guild.voice_client
    if not c or not vc or vc.is_playing() or vc.is_paused():
        return
    konum = 0
    if c.yeniden and c.su_an:
        c.yeniden, konum = False, int(c.gecen)
    else:
        onceki = c.su_an
        if onceki:  # şarkı hemen bittiyse çalınamıyor demektir
            kisa = c.basla and time.time() - c.basla < 3 and onceki["sure"] > 10
            c.hata_serisi = c.hata_serisi + 1 if kisa else 0
        if c.hata_serisi >= 3:
            c.hata_serisi, c.su_an, c.dongu, c.otomatik = 0, None, "kapali", False
            c.kuyruk.clear()
            return await c.kanal.send(T("Şarkılar arka arkaya çalınamadı, müzik durduruldu.",
                                        "Songs failed repeatedly, playback stopped."))
        if onceki and c.dongu == "parca":
            c.kuyruk.insert(0, onceki)
        elif onceki and c.dongu == "kuyruk":
            c.kuyruk.append(onceki)
        if not c.kuyruk and c.otomatik and onceki:
            try:  # benzer şarkı: aynı sanatçıdan henüz çalınmamış bir sonuç
                for ek in ("mix", "official", "live"):
                    aday = await parca_bul(f"{onceki['sanatci']} {ek}", onceki["isteyen"])
                    if aday["sayfa"] not in c.calinanlar:
                        c.kuyruk.append(aday)
                        break
            except Exception as hata:
                print("Otomatik oynatma:", hata)
        if not c.kuyruk:
            c.su_an = None
            return
        c.su_an, c.gecen = c.kuyruk.pop(0), 0
        c.calinanlar = (c.calinanlar + [c.su_an["sayfa"]])[-30:]
    await adresi_tazele(c.su_an)
    dongu = asyncio.get_running_loop()

    def bitti(hata):
        if hata:
            print("Ses hatası:", hata)
        asyncio.run_coroutine_threadsafe(siradaki(guild), dongu)

    try:
        vc.play(ses_kaynagi(c, konum), after=bitti)
    except (discord.ClientException, OSError) as hata:
        print("Çalınamadı:", hata)
        return await c.kanal.send(T("Ses başlatılamadı (FFmpeg kurulu mu?).", "Could not start audio (is FFmpeg installed?)."))
    c.basla = time.time()
    if not konum:
        try:
            if c.mesaj:
                await c.mesaj.delete()
        except discord.HTTPException:
            pass
        c.mesaj = await c.kanal.send(view=MuzikPaneli(guild), file=await muzik_resmi(c))

@bot.listen("on_voice_state_update")
async def muzik_ses_durumu(uye, once, sonra):
    g = uye.guild
    if g.id != SUNUCU_ID or g.id not in CALARLAR:
        return
    if uye.id == bot.user.id and once.channel and not sonra.channel:
        return await muzik_kapat(g)
    vc = g.voice_client
    if vc and once.channel == vc.channel and not any(not m.bot for m in vc.channel.members):
        await asyncio.sleep(60)
        vc = g.voice_client
        if vc and not any(not m.bot for m in vc.channel.members):
            await muzik_kapat(g)

@bot.command(name="oynat", aliases=["play", "p"])
async def m_oynat(ctx, *, sarki: str):
    if not ctx.author.voice:
        return await ctx.send(T("Önce bir ses kanalına gir.", "Join a voice channel first."))
    vc = ctx.guild.voice_client
    if vc and vc.channel != ctx.author.voice.channel and not yetki(ctx.author).administrator:
        return await ctx.send(T("Bot başka bir ses kanalında.", "The bot is in another voice channel."))
    async with ctx.typing():
        try:
            parca = await parca_bul(sarki, ctx.author.id)
        except ValueError as hata:
            return await ctx.send(f"{E['red']} {hata}")
        except ImportError:
            return await ctx.send(f"{E['red']} yt-dlp kurulu değil.")
        except Exception as hata:
            print("Müzik araması:", repr(hata))
            return await ctx.send(T("Şarkı alınamadı (YouTube bu sunucuyu engelliyor olabilir).",
                                    "Could not fetch the song (YouTube may be blocking this server)."))
    try:
        async with MUZIK_KILIDI:  # iki kişi aynı anda yazarsa tek bağlantı kurulur
            vc = ctx.guild.voice_client or await ctx.author.voice.channel.connect(self_deaf=True)
    except (discord.ClientException, asyncio.TimeoutError, RuntimeError) as hata:
        print("Ses bağlantısı:", repr(hata))
        return await ctx.send(T("Ses kanalına bağlanılamadı.", "Could not connect to voice."))
    c = CALARLAR.setdefault(ctx.guild.id, Calar(ctx.channel))
    if len(c.kuyruk) >= 50:
        return await ctx.send(T("Kuyruk dolu (50).", "Queue is full (50)."))
    c.kuyruk.append(parca)
    await ctx.send(f"{E['onay']} {T('Kuyruğa eklendi', 'Added to queue')}: **{parca['ad']}**")
    if not vc.is_playing() and not vc.is_paused():
        await siradaki(ctx.guild)

async def muzik_hazir(ctx):
    c = CALARLAR.get(ctx.guild.id)
    if not c or not ctx.guild.voice_client:
        await ctx.send(T("Şu an müzik çalmıyor.", "Nothing is playing."))
    elif not muzik_yetkisi(ctx.author, ctx.guild):
        await ctx.send(T("Botla aynı ses kanalında olmalısın.", "Join the bot's voice channel first."))
    else:
        return c

@bot.command(name="duraklat", aliases=["pause"])
async def m_duraklat(ctx):
    if c := await muzik_hazir(ctx):
        c.gecen, c.basla = c.konum(), 0
        ctx.guild.voice_client.pause()
        await ctx.send(T("Duraklatıldı.", "Paused."))

@bot.command(name="devam", aliases=["resume"])
async def m_devam(ctx):
    if c := await muzik_hazir(ctx):
        ctx.guild.voice_client.resume()
        c.basla = time.time()
        await ctx.send(T("Devam ediyor.", "Resumed."))

@bot.command(name="atla", aliases=["skip", "s"])
async def m_atla(ctx):
    if c := await muzik_hazir(ctx):
        c.dongu, c.basla = "kapali", 0
        ctx.guild.voice_client.stop()
        await ctx.send(T("Atlandı.", "Skipped."))

@bot.command(name="durdur", aliases=["stop"])
async def m_durdur(ctx):
    if await muzik_hazir(ctx):
        await muzik_kapat(ctx.guild)
        await ctx.send(T("Müzik kapatıldı.", "Music stopped."))

@bot.command(name="kuyruk", aliases=["queue", "q"])
async def m_kuyruk(ctx):
    if c := await muzik_hazir(ctx):
        liste = "\n".join(f"**{n}.** {p['ad'][:60]} ({sure_kisa(p['sure'])})" for n, p in enumerate(c.kuyruk[:15], 1))
        su = c.su_an["ad"] if c.su_an else "-"
        await bildir(ctx, f"{T('Çalan', 'Playing')}: **{su}**\n\n{liste or T('Kuyruk boş.', 'Queue is empty.')}", T("Kuyruk", "Queue"))

@bot.command(name="cikar", aliases=["çıkar", "remove"])
async def m_cikar(ctx, sira: int):
    if c := await muzik_hazir(ctx):
        if not 1 <= sira <= len(c.kuyruk):
            return await ctx.send(T("Geçersiz sıra.", "Invalid position."))
        await ctx.send(f"{E['onay']} {T('Çıkarıldı', 'Removed')}: {c.kuyruk.pop(sira - 1)['ad']}")

@bot.command(name="ses", aliases=["volume"])
async def m_ses(ctx, yuzde: commands.Range[int, 0, 100]):
    if c := await muzik_hazir(ctx):
        c.ses = yuzde / 100
        if ctx.guild.voice_client.source:
            ctx.guild.voice_client.source.volume = c.ses
        await ctx.send(f"{T('Ses', 'Volume')}: %{yuzde}")

@bot.command(name="filtre", aliases=["filter"])
async def m_filtre(ctx, ad: str = ""):
    if c := await muzik_hazir(ctx):
        if ad.lower() not in FILTRELER:
            return await ctx.send(T("Filtreler: ", "Filters: ") + ", ".join(FILTRELER))
        filtre_ayarla(ctx.guild, ad.lower())
        await ctx.send(f"{E['onay']} {FILTRELER[c.filtre][0]}")

@bot.command(name="dil", aliases=["language"])
@izin(administrator=True)
async def m_dil(ctx, kod: str = ""):
    if kod.lower() not in ("tr", "en"):
        return await ctx.send("Kullanım / Usage: `dil tr` veya / or `dil en`")
    D["ayar"]["dil"] = kod.lower()
    kaydet()
    await ctx.send(T("Dil: Türkçe", "Language: English"))

KATEGORILER.insert(-1, ("gonder", "Müzik", "YouTube ve Spotify'dan müzik", [
    (x, "Ses kanalında olmak") for x in ("oynat şarkı", "duraklat", "devam", "atla", "durdur", "kuyruk",
     "cikar sıra", "ses 0-100", "filtre ad")] + [("dil tr|en", "Yönetici")]))

# ---------- Olaylar ----------
@bot.event
async def on_message(msg):
    if msg.author.bot or not msg.guild or msg.guild.id != SUNUCU_ID:
        return
    if not msg.content.startswith(tuple(p + "afk" for p in PREFIXLER)):
        await afk_kontrol(msg)
    if msg.content.startswith(PREFIXLER):
        return await bot.process_commands(msg)
    await sistem_kanallari(msg)

    if msg.channel.id == ayar("m_kanal"):
        rol = msg.guild.get_role(ayar("m_rol", 0))
        if rol:
            await rol_islem(msg.author, rol)

    if emoji := D["vote"].get(str(msg.channel.id)):
        try:
            await msg.add_reaction(emoji)
        except discord.HTTPException:
            pass

    if ayar("d_acik") and msg.channel.id == ayar("d_kanal"):
        await pass_devret(msg)

async def devir_karti(msg, metin, basarili):
    resim = sunucu_resmi(msg.guild)
    e = discord.Embed(description=f"{E['onay' if basarili else 'red']} {metin}",
                      color=0x3B82F6 if basarili else 0xE74C3C, timestamp=discord.utils.utcnow())
    e.set_author(name=msg.guild.name, icon_url=resim)
    e.set_thumbnail(url=resim)
    e.set_footer(text=ALT_YAZI, icon_url=bot.user.display_avatar.url)
    try:
        await msg.reply(embed=e, mention_author=False)
    except discord.HTTPException:
        pass

async def pass_devret(msg):
    if len(msg.mentions) != 1:
        return await devir_karti(msg, "Pass rolünüzü devretmek için mesajınızda bir kişiyi etiketlemeniz "
            "gerekiyor. Devretmek istediğiniz kişiyi etiketleyip mesajı yeniden gönderin.", False)
    hedef = msg.mentions[0]
    if not isinstance(hedef, discord.Member) or hedef.bot or hedef == msg.author:
        return await devir_karti(msg, "Passınızı kendinize veya bir bota devredemezsiniz.", False)
    roller = [r for rid in ayar("d_roller", []) if (r := msg.guild.get_role(rid)) and r in msg.author.roles]
    if not roller:
        return await devir_karti(msg, "Üzerinizde devredilebilecek bir pass rolü yok.", False)
    roller = [r for r in roller if r not in hedef.roles]
    if not roller:
        return await devir_karti(msg, "Etiketlediğiniz kullanıcıda bu pass rolleri zaten var.", False)

    devredilen = 0
    for rol in roller:
        if not await rol_islem(hedef, rol):
            continue
        if not await rol_islem(msg.author, rol, False):
            await rol_islem(hedef, rol, False)
            continue
        devredilen += 1
        for c in D["confirm"].values():
            if c["rol"] == rol.id and msg.author.id in c["uyeler"]:
                c["uyeler"].append(hedef.id)
                if msg.author.id in c["evet"]:
                    c["evet"].append(hedef.id)
    if not devredilen:
        return await devir_karti(msg, "Roller devredilemedi, yetkiliye bildirin.", False)
    kaydet()
    await devir_karti(msg, f"Pass rolleriniz **{discord.utils.escape_markdown(hedef.name)}** kullanıcısına "
        "başarıyla devredildi. Roller üzerinizden alındı ve karşı tarafa verildi.", True)

@bot.event
async def on_member_join(uye):  # sunucudan çık-gir ile cezadan kaçılmasın
    for c in D["cezalar"]:
        if uye.id in c["uyeler"] and (rol := uye.guild.get_role(c["rol"])):
            await rol_islem(uye, rol)

@tasks.loop(seconds=5)
@guvenli
async def sureler():
    guild = bot.get_guild(SUNUCU_ID)
    if not guild:
        return
    simdi = time.time()

    for mid, c in list(D["confirm"].items()):
        if c["bitis"] <= simdi:
            await confirm_bitir(guild, mid)

    for c in [x for x in D["cezalar"] if x["bitis"] <= simdi]:
        D["cezalar"].remove(c)
        rol = guild.get_role(c["rol"])
        for uid in c["uyeler"]:
            baska = any(uid in x["uyeler"] and x["rol"] == c["rol"] for x in D["cezalar"])
            uye = guild.get_member(uid)
            if rol and uye and not baska:
                await rol_islem(uye, rol, False)
        kaydet()

@sureli_kontrol.before_loop
async def sureli_bekle():
    await bot.wait_until_ready()

@sureler.before_loop
async def hazir_bekle():
    await bot.wait_until_ready()

# Render Web Service açık bir port ister
class Saglik(BaseHTTPRequestHandler):
    def do_GET(self):
        govde, tur = b"OK", "text/plain"
        if self.path == "/tablo":
            satirlar = "".join(f"<tr><td>{n}</td><td>{html.escape(a)}</td><td>{m}</td><td>{k}</td><td>{p}</td></tr>"
                               for n, a, (m, k, p) in puan_durumu())
            govde = (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                     f"<title>E-Tablo</title><body style='font-family:sans-serif;background:#16192d;color:#fff'>"
                     f"<h2>{html.escape(ALT_YAZI)} E-Tablo</h2><table cellpadding=8><tr><th>#<th>Takım<th>Maç"
                     f"<th>Kill<th>Puan{satirlar}</table>").encode()
            tur = "text/html; charset=utf-8"
        if self.path.startswith("/dokum/") and (d := D.get("dokumler", {}).get(self.path[7:])) is not None:
            govde, tur = d.encode(), ("text/html" if d.startswith("<!") else "text/plain") + "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Security-Policy", "default-src 'none'; img-src https:; style-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(govde)

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    if not SUNUCU_ID or not TOKEN:
        raise SystemExit("TOKEN ortam değişkenini ve main.py'deki SUNUCU_ID'yi doldur.")
    if port := os.getenv("PORT"):
        sunucu = ThreadingHTTPServer(("0.0.0.0", int(port)), Saglik)
        threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    bot.run(TOKEN)