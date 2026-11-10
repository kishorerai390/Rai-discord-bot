import os
import math
from PIL import Image, ImageDraw, ImageFont

def create_mockup(out_path):
    width = 1000
    height = 760
    
    # Discord dark theme background #313338
    bg_color = (49, 51, 56)
    img = Image.new("RGBA", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Fonts
    font_dir = r"C:\Windows\Fonts"
    f_segoe = os.path.join(font_dir, "segoeui.ttf")
    f_segoe_bold = os.path.join(font_dir, "segoeuib.ttf")
    f_consola = os.path.join(font_dir, "consola.ttf")

    title_font = ImageFont.truetype(f_segoe_bold, 18)
    sub_font = ImageFont.truetype(f_segoe, 14)
    small_font = ImageFont.truetype(f_segoe, 12)
    small_bold = ImageFont.truetype(f_segoe_bold, 12)
    mono_font = ImageFont.truetype(f_consola, 13)
    btn_font = ImageFont.truetype(f_segoe_bold, 13)

    # 1. Top Channel Bar
    draw.rectangle([(0, 0), (width, 48)], fill=(43, 45, 49))
    draw.line([(0, 48), (width, 48)], fill=(30, 31, 34), width=1)
    
    # Voice status dot (green)
    draw.ellipse([(20, 19), (30, 29)], fill=(35, 165, 89))
    draw.text((38, 14), "#  Fun Time!  —  Rem Sound Studio Active", fill=(219, 222, 225), font=small_bold)
    draw.text((width - 230, 14), "Lossless 320kbps Master Opus", fill=(148, 155, 164), font=small_font)

    # 2. Bot Avatar & Username
    avatar_size = 44
    avatar_x, avatar_y = 30, 70
    
    rem_avatar_path = r"F:\Bot-Staging\public\rem_avatar_static.png"
    if os.path.exists(rem_avatar_path):
        try:
            av = Image.open(rem_avatar_path).convert("RGBA")
            av = av.resize((avatar_size, avatar_size), Image.Resampling.LANCZOS)
            mask = Image.new("L", (avatar_size, avatar_size), 0)
            mask_draw = ImageDraw.Draw(mask)
            mask_draw.ellipse([(0, 0), (avatar_size, avatar_size)], fill=255)
            img.paste(av, (avatar_x, avatar_y), mask)
        except Exception:
            draw.ellipse([(avatar_x, avatar_y), (avatar_x + avatar_size, avatar_y + avatar_size)], fill=(168, 85, 247))
    else:
        draw.ellipse([(avatar_x, avatar_y), (avatar_x + avatar_size, avatar_y + avatar_size)], fill=(168, 85, 247))

    # Username + App Badge
    draw.text((86, 68), "Rem", fill=(242, 243, 245), font=ImageFont.truetype(f_segoe_bold, 16))
    
    badge_x = 132
    draw.rounded_rectangle([(badge_x, 70), (badge_x + 36, 88)], radius=3, fill=(88, 101, 242))
    draw.text((badge_x + 6, 71), "APP", fill=(255, 255, 255), font=ImageFont.truetype(f_segoe_bold, 11))
    
    draw.text((badge_x + 46, 70), "Today at 11:27 PM", fill=(148, 155, 164), font=small_font)

    # 3. Main Embed Card
    embed_x = 86
    embed_y = 100
    embed_w = 820
    embed_h = 330
    
    # Embed Card Background
    draw.rounded_rectangle([(embed_x, embed_y), (embed_x + embed_w, embed_y + embed_h)], radius=6, fill=(43, 45, 49))
    # Left accent border (Neon Violet)
    draw.rounded_rectangle([(embed_x, embed_y), (embed_x + 5, embed_y + embed_h)], radius=3, fill=(168, 85, 247))

    # Studio Header Pill
    pill_w = 295
    draw.rounded_rectangle([(embed_x + 18, embed_y + 16), (embed_x + 18 + pill_w, embed_y + 40)], radius=12, fill=(88, 28, 135))
    draw.text((embed_x + 30, embed_y + 20), "✦  REM SOUND STUDIO   |   HI-FI 320KBPS", fill=(216, 180, 254), font=small_bold)

    # Song Title
    song_title = "Radhimaa [From \"Think Indie\"] (feat. Sai Smriti)"
    draw.text((embed_x + 18, embed_y + 50), song_title, fill=(56, 189, 248), font=title_font)

    # Meta tags
    draw.text((embed_x + 18, embed_y + 80), "Artist: Sai Abhyankkar", fill=(226, 232, 240), font=sub_font)
    draw.text((embed_x + 230, embed_y + 80), "•   Requester: @TheRealRai", fill=(167, 139, 250), font=sub_font)

    draw.text((embed_x + 18, embed_y + 104), "Engine: 320kbps Master Opus Lossless", fill=(148, 163, 184), font=small_font)
    draw.text((embed_x + 270, embed_y + 104), "•   Mode: 24/7 Voice Stay Ambient Active", fill=(52, 211, 153), font=small_font)

    # Visualizer & Interactive Progress Bar Box
    viz_bg_y = embed_y + 132
    viz_w = embed_w - 200
    viz_h = 64
    draw.rounded_rectangle([(embed_x + 18, viz_bg_y), (embed_x + 18 + viz_w, viz_bg_y + viz_h)], radius=8, fill=(30, 31, 35))
    
    # Draw real spectrum equalizer bars on left and right
    bar_heights_left = [8, 14, 20, 26, 18, 12]
    bar_heights_right = [12, 18, 26, 20, 14, 8]
    bar_start_x = embed_x + 28
    for i, bh in enumerate(bar_heights_left):
        bx = bar_start_x + i * 7
        by = viz_bg_y + 24 - (bh // 2)
        draw.rounded_rectangle([(bx, by), (bx + 4, by + bh)], radius=2, fill=(236, 72, 153))

    # Time display & Progress line
    track_pos_str = "01:24"
    track_dur_str = "03:45"
    draw.text((embed_x + 80, viz_bg_y + 16), track_pos_str, fill=(226, 232, 240), font=mono_font)
    
    # Visual track bar
    pb_start_x = embed_x + 130
    pb_w = 260
    pb_y = viz_bg_y + 23
    draw.line([(pb_start_x, pb_y), (pb_start_x + pb_w, pb_y)], fill=(71, 85, 105), width=4)
    # Played portion (40%)
    played_w = int(pb_w * 0.38)
    draw.line([(pb_start_x, pb_y), (pb_start_x + played_w, pb_y)], fill=(168, 85, 247), width=4)
    # Scrubber handle
    draw.ellipse([(pb_start_x + played_w - 5, pb_y - 5), (pb_start_x + played_w + 5, pb_y + 5)], fill=(255, 255, 255))
    
    draw.text((pb_start_x + pb_w + 12, viz_bg_y + 16), track_dur_str, fill=(226, 232, 240), font=mono_font)

    # Right side spectrum bars
    r_bar_start_x = pb_start_x + pb_w + 64
    for i, bh in enumerate(bar_heights_right):
        bx = r_bar_start_x + i * 7
        by = viz_bg_y + 24 - (bh // 2)
        draw.rounded_rectangle([(bx, by), (bx + 4, by + bh)], radius=2, fill=(168, 85, 247))

    # Hype & Vibe Match line
    draw.text((embed_x + 28, viz_bg_y + 40), "♥ Room Hype: 28 Vibes (Room is on Fire!)    •    AI Vibe Match: 98% (Next: Pavazha Malli)", fill=(251, 191, 36), font=small_bold)

    # Rem Speech / Dialogue Bubble (High contrast)
    speech_y = embed_y + 206
    draw.rounded_rectangle([(embed_x + 18, speech_y), (embed_x + 18 + viz_w, speech_y + 58)], radius=8, fill=(39, 24, 58), outline=(168, 85, 247), width=1)
    draw.text((embed_x + 28, speech_y + 8), "Rem says (Devoted Maid):", fill=(244, 114, 182), font=small_bold)
    draw.text((embed_x + 28, speech_y + 28), "\"Master Rai, let the bass drop nya~ I queued Pavazha Malli next for you!\"", fill=(255, 255, 255), font=sub_font)

    # Thumbnail Art on right
    thumb_x = embed_x + embed_w - 156
    thumb_y = embed_y + 46
    thumb_size = 138
    draw.rounded_rectangle([(thumb_x, thumb_y), (thumb_x + thumb_size, thumb_y + thumb_size)], radius=12, fill=(30, 31, 34), outline=(168, 85, 247), width=2)
    
    if os.path.exists(rem_avatar_path):
        try:
            th = Image.open(rem_avatar_path).convert("RGBA")
            th = th.resize((thumb_size - 4, thumb_size - 4), Image.Resampling.LANCZOS)
            img.paste(th, (thumb_x + 2, thumb_y + 2))
        except Exception:
            pass

    # Footer
    draw.text((embed_x + 18, embed_y + embed_h - 26), "Queue: 94 tracks   •   Rem Hi-Fi Sound Studio   •   Latency: 12ms", fill=(148, 155, 164), font=small_font)

    # 4. Interactive 3-Row Signature Deck
    deck_y = embed_y + embed_h + 16

    def draw_button(x, y, w, h, icon, label, bg_color, text_color=(255, 255, 255)):
        draw.rounded_rectangle([(x, y), (x + w, y + h)], radius=4, fill=bg_color)
        full_text = f"{icon}  {label}" if icon else label
        bbox = draw.textbbox((0, 0), full_text, font=btn_font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text((x + (w - tw) // 2, y + (h - th) // 2 - 1), full_text, fill=text_color, font=btn_font)

    btn_h = 38
    gap = 8
    
    # Row 0: Transport Core (Centered, clean)
    r0_btns = [
        ("<<", "15s", (78, 80, 88), 110),
        ("||", "Pause", (88, 101, 242), 140),     # Highlighted Blurple
        (">>", "15s", (78, 80, 88), 110),
        (">|", "Skip", (78, 80, 88), 110),
        ("★", "Vibe Shift", (147, 51, 234), 160), # Signature Violet
    ]
    cur_x = embed_x
    for icon, label, bg, w in r0_btns:
        draw_button(cur_x, deck_y, w, btn_h, icon, label, bg)
        cur_x += w + gap

    # Row 1: Character & DJ Controls (Exclusive to Rem)
    deck_y += btn_h + gap
    r1_btns = [
        ("🎙", "Rem Voice DJ", (219, 39, 119), 160),  # Pink
        ("♥", "Room Hype (28)", (225, 29, 72), 170), # Crimson
        ("♫", "Live Lyrics", (78, 80, 88), 140),     # Neutral
        ("🎛", "DSP Studio", (13, 148, 136), 170),   # Teal
    ]
    cur_x = embed_x
    for icon, label, bg, w in r1_btns:
        draw_button(cur_x, deck_y, w, btn_h, icon, label, bg)
        cur_x += w + gap

    # Row 2: Live Soundboard Drops (Sound FX)
    deck_y += btn_h + gap
    r2_btns = [
        ("💥", "Airhorn Drop", (217, 119, 6), 150),    # Amber
        ("👏", "Crowd Cheers", (5, 150, 105), 150),   # Emerald
        ("🥁", "Ba-Dum-Tss", (79, 70, 229), 160),     # Indigo
        ("🌸", "Rem Cheer", (192, 38, 211), 160),     # Fuchsia
    ]
    cur_x = embed_x
    for icon, label, bg, w in r2_btns:
        draw_button(cur_x, deck_y, w, btn_h, icon, label, bg)
        cur_x += w + gap

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG")
    print("Mockup generated successfully at:", out_path)

if __name__ == "__main__":
    target = r"C:\Users\kishore\.gemini\antigravity\brain\4593ec1c-0116-439c-8c63-c33db82be876\rem_sound_stage_mockup.png"
    create_mockup(target)
