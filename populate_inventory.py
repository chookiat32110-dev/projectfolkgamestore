# populate_inventory.py
# (fixed: writes account_user/account_pass + normalize platforms + FORCE ALL AVAILABLE)

from db_helper import StoreDB, normalize_platform

DB_PATH = "folkgamestore.db"   # แก้เป็น path ฐานข้อมูลที่ใช้จริงได้
db = StoreDB(DB_PATH)

# ★ ถ้า True จะ “บังคับ” ให้ทุกชิ้นเป็นว่าง (is_sold=0) แม้จะส่ง sold=True มาก็ตาม
FORCE_ALL_AVAILABLE = True


def reset_all_to_available():
    """
    เคลียร์สถานะขายออกของสต็อกเดิมทั้งหมดในฐานข้อมูล
    - is_sold = 0
    - sold_at = NULL
    ใช้กรณีต้องการรีเซ็ตให้ 'ว่างทั้งหมด' ทันที
    """
    c = db.conn.cursor()
    c.execute("UPDATE inventory SET is_sold=0, sold_at=NULL")
    db.conn.commit()


def add(platform, title, username, password, note="", sold=False):
    """
    เพิ่มสต็อกโดยบันทึกลงคอลัมน์ใหม่:
      - account_user = username
      - account_pass = password
      - account      = 'ไอดี: ...\\nรหัส: ...' (เก็บสำรองแบบ legacy)
    """
    plat = normalize_platform(platform)
    legacy = f"ไอดี: {username}\nรหัส: {password}"

    cur = db.conn.cursor()
    cur.execute(
        """
        INSERT INTO inventory (platform, title, account_user, account_pass, note, account, is_sold, sold_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, NULL)
        """,
        (plat, title, username, password, note, legacy)
    )
    inv_id = cur.lastrowid

    # ถ้าไม่บังคับทั้งหมดให้ว่าง และ caller ระบุ sold=True ค่อย mark ขายแล้ว
    if not FORCE_ALL_AVAILABLE and sold:
        cur.execute(
            "UPDATE inventory SET is_sold=1, sold_at=datetime('now','localtime') WHERE id=?",
            (inv_id,)
        )

    db.conn.commit()


def fix_platforms():
    """
    บังคับให้ทุกแถวใน inventory ใช้ชื่อแพลตฟอร์มมาตรฐาน:
      Steam / EA / ROV / Valorant
    """
    c = db.conn.cursor()
    # กลุ่ม EA
    c.execute("UPDATE inventory SET platform='EA' WHERE lower(platform) IN ('ea','origin')")
    # Steam
    c.execute("UPDATE inventory SET platform='Steam' WHERE lower(platform)='steam'")
    # ROV
    c.execute("UPDATE inventory SET platform='ROV' WHERE lower(platform) IN ('rov','arena of valor','aov')")
    # Valorant
    c.execute("UPDATE inventory SET platform='Valorant' WHERE lower(platform) IN ('valorant','riot','riot games')")
    db.conn.commit()


# -------------------- เติมข้อมูลสต็อก --------------------

# ก่อนเติม: รีเซ็ตให้ 'ว่างทั้งหมด' สำหรับข้อมูลเดิม
reset_all_to_available()

# ---------- STEAM ----------
add("Steam", "MARVEL'S SPIDER-MAN 2", "steam_spm2_01", "Pw-Spm2-9aZ1",
    "โหมดเนื้อเรื่องเต็ม • ต้องติดตั้ง Steam • EN/TH บางส่วน")
add("Steam", "MARVEL'S SPIDER-MAN 2", "steam_spm2_02", "Pw-Spm2-pQ47", "-")

add("Steam", "THE WITCHER 3 : COMPLETE EDITION", "steam_tw3_01", "Pw-Tw3-cE55",
    "รวม DLC ครบ • รองรับม็อด • ออฟไลน์ได้")
add("Steam", "THE WITCHER 3 : COMPLETE EDITION", "steam_tw3_02", "Pw-Tw3-Uz11", "สำรอง")

add("Steam", "THE LAST OF US PART I", "steam_tlou1_01", "Pw-Tlou1-kN73",
    "สเปกค่อนข้างสูง • คู่มือติดตั้งให้")
add("Steam", "THE LAST OF US PART I", "steam_tlou1_02", "Pw-Tlou1-Qh28", "-")

add("Steam", "ATTACK ON TITAN 2 : FINAL BATTLE", "steam_aot2_01", "Pw-Aot2-Lm64",
    "โหมดเนื้อเรื่อง/ไททัน • ไม่มีออนไลน์")
add("Steam", "ATTACK ON TITAN 2 : FINAL BATTLE", "steam_aot2_02", "Pw-Aot2-sP90",
    "ใช้บัญชีที่ร้านเตรียมไว้")

add("Steam", "METAL GEAR RISING: REVENGEANCE", "steam_mgr_01", "Pw-Mgr-1aA2",
    "แอ็คชันลื่นไหล 60FPS • ออฟไลน์")
add("Steam", "METAL GEAR RISING: REVENGEANCE", "steam_mgr_02", "Pw-Mgr-7bB8", "คู่มือสั้น ๆ")

add("Steam", "HOGWARTS LEGACY: DELUXE", "steam_hog_01", "Pw-Hog-fG33",
    "Deluxe • ภาษาอังกฤษ • อ่านขั้นตอนก่อนใช้งาน")
add("Steam", "HOGWARTS LEGACY: DELUXE", "steam_hog_02", "Pw-Hog-pL92", "สำรอง")

add("Steam", "DEMON SLAYER YAIBA", "steam_ds_01", "Pw-Ds-2Yv1",
    "เนื้อเรื่อง • รองรับคอนโทรลเลอร์ • ออฟไลน์")
add("Steam", "DEMON SLAYER YAIBA", "steam_ds_02", "Pw-Ds-8Qk4", "-")

add("Steam", "ONE PIECE PIRATE WARRIORS 4", "steam_opw4_01", "Pw-Op4-Re77",
    "มุโซ่บู๊ล้างผลาญ • สเปกกลาง • บัญชีร้าน")
add("Steam", "ONE PIECE PIRATE WARRIORS 4", "steam_opw4_02", "Pw-Op4-Wm63", "สำรอง")

add("Steam", "MORTAL KOMBAT 10 & 11 ULTIMATE", "steam_mk_01", "Pw-Mk-Rs51",
    "รวม 10/11 Ultimate • ออฟไลน์ • ปิดกันออนไลน์")
add("Steam", "MORTAL KOMBAT 10 & 11 ULTIMATE", "steam_mk_02", "Pw-Mk-Mu04", "สำรอง")

# ---------- EA ----------
add("EA", "EA SPORTS FC 24 (Ultimate Team)", "ea_fc24_01", "Pw-FC24-7rA9",
    "UT/Career/Kick-Off • EN/TH • EA App (บัญชีร้าน)")
add("EA", "EA SPORTS FC 24 (Ultimate Team)", "ea_fc24_02", "Pw-FC24-5mS8", "-")

add("EA", "Battlefield 2042", "ea_bf2042_01", "Pw-BF42-1dE4",
    "Solo/Co-op บอท • Frostbite • Win10/11 64-bit")
add("EA", "Battlefield 2042", "ea_bf2042_02", "Pw-BF42-9kP3", "แนบคู่มือหลังชำระ")

add("EA", "STAR WARS Jedi: Survivor", "ea_jedi_01", "Pw-Jedi-2sV7",
    "Action-Adventure • เสียง EN / ซับ EN")
add("EA", "STAR WARS Jedi: Survivor", "ea_jedi_02", "Pw-Jedi-8nJ5", "ปรับกราฟิกได้ตามสเปก")

add("EA", "Need for Speed Heat", "ea_nfs_01", "Pw-Nfs-3pB1",
    "แข่งรถ Open-world • จอย XInput • EA App")
add("EA", "Need for Speed Heat", "ea_nfs_02", "Pw-Nfs-6gF4", "-")

add("EA", "EA SPORTS FC 25", "ea_fc25_01", "Pw-FC25-4qT2",
    "ภาคล่าสุด • EN/TH • แนะนำ SSD • ออฟไลน์")
add("EA", "EA SPORTS FC 25", "ea_fc25_02", "Pw-FC25-9yD6", "สำรอง")

add("EA", "The Sims 4 (Pack Bundle)", "ea_sims4_01", "Pw-Sims4-0hH3",
    "รวมแพ็คเสริม • EN (มี Mod TH) • คู่มือติดตั้ง")
add("EA", "The Sims 4 (Pack Bundle)", "ea_sims4_02", "Pw-Sims4-5nV8", "EA App")

# ---------- ROV ----------
add("ROV", "ROV – Acc A", "rov_a_01", "Pw-RovA-3sD1",
    "ฮีโร่หลัก Airi/Hayate/Violet • สกินหายาก 3 (รวม Evo) • Rank Diamond")
add("ROV", "ROV – Acc A", "rov_a_02", "Pw-RovA-8kL5", "-")

add("ROV", "ROV – Acc B", "rov_b_01", "Pw-RovB-2pJ7",
    "ฮีโร่ 60+ • สกิน Legend 1 • WR~55% • ไม่มีโปร")
add("ROV", "ROV – Acc B", "rov_b_02", "Pw-RovB-6wN4", "สำรอง")

add("ROV", "ROV – Acc C", "rov_c_01", "Pw-RovC-1fR9",
    "เมน Mid/Lane • สกิน ~25 • Rank Platinum (สูงสุด Diamond)")
add("ROV", "ROV – Acc C", "rov_c_02", "Pw-RovC-7eQ6", "รูนพร้อม")

add("ROV", "ROV – Acc D", "rov_d_01", "Pw-RovD-4gM2",
    "ป่าเด่น Wukong/Kriknak • Collector 2 • ประวัติดี")
add("ROV", "ROV – Acc D", "rov_d_02", "Pw-RovD-9cH8", "ยืนยันอุปกรณ์แล้ว")

add("ROV", "ROV – Acc E", "rov_e_01", "Pw-RovE-5vB3",
    "ฮีโร่ 45+ • สกิน Epic หลายตัว • Rank Gold+")
add("ROV", "ROV – Acc E", "rov_e_02", "Pw-RovE-0mK7", "เปลี่ยนอีเมล/รหัสได้")

add("ROV", "ROV – Acc F", "rov_f_01", "Pw-RovF-8xT5",
    "ไอดีสำรอง • สกิน ~10 • เหมาะเริ่มต้น")
add("ROV", "ROV – Acc F", "rov_f_02", "Pw-RovF-2qC1", "สำรอง")

add("ROV", "ROV – Acc G", "rov_g_01", "Pw-RovG-6pW9",
    "เมน ADC/Assassin • สกิน Limited บางชุด • Rank Diamond 3")
add("ROV", "ROV – Acc G", "rov_g_02", "Pw-RovG-1uR6", "-")

add("ROV", "ROV – Acc H", "rov_h_01", "Pw-RovH-3jN0",
    "ไอดีใหม่ Unrank • พื้นฐานครบ • พร้อมผูกเอง")
add("ROV", "ROV – Acc H", "rov_h_02", "Pw-RovH-7yL8", "สำรอง")

add("ROV", "ROV – Acc I", "rov_i_01", "Pw-RovI-4nV2",
    "Meta ครบ • เหลือ BP/Ruby เล็กน้อย • Rank Gold 4")
add("ROV", "ROV – Acc I", "rov_i_02", "Pw-RovI-9aS5",
    "เปลี่ยนเบอร์/อีเมลได้")

# ---------- VALORANT ----------
add("Valorant", "VALORANT – Acc A", "valo_a_01", "Pw-ValA-5rP1",
    "TH/SG • Platinum 1 • Skin ~10 • อีเมลสำรอง")
add("Valorant", "VALORANT – Acc A", "valo_a_02", "Pw-ValA-8mZ4", "สำรอง")

add("Valorant", "VALORANT – Acc B", "valo_b_01", "Pw-ValB-1kH7",
    "TH • Gold 2 • ไม่มี Ban • เปลี่ยนรหัสได้")
add("Valorant", "VALORANT – Acc B", "valo_b_02", "Pw-ValB-6tE3", "-")

add("Valorant", "VALORANT – Acc C", "valo_c_01", "Pw-ValC-2qU9",
    "SG • Silver 3 • BP Lv.20 • มี VP นิดหน่อย")
add("Valorant", "VALORANT – Acc C", "valo_c_02", "Pw-ValC-7yJ5", "สำรอง")

add("Valorant", "VALORANT – Acc D", "valo_d_01", "Pw-ValD-4nM2",
    "TH • Diamond 1 • สกินพรีเมียม 5 ชุด • ผูกเบอร์แล้ว")
add("Valorant", "VALORANT – Acc D", "valo_d_02", "Pw-ValD-9cX8", "สำรอง")

add("Valorant", "VALORANT – Acc E", "valo_e_01", "Pw-ValE-3sB6",
    "TH • Ascendant 1 • Reaver/Oni/Prime • อีเมลแท้")
add("Valorant", "VALORANT – Acc E", "valo_e_02", "Pw-ValE-0hQ3", "สำรอง")

add("Valorant", "VALORANT – Acc F", "valo_f_01", "Pw-ValF-8vT5",
    "SG • Gold 1 • Skin 6 ชิ้น • Riot ID")
add("Valorant", "VALORANT – Acc F", "valo_f_02", "Pw-ValF-2pC1", "สำรอง")

add("Valorant", "VALORANT – Acc G", "valo_g_01", "Pw-ValG-6wR9",
    "TH • Immortal 1 (เดิม) • มี BP หลายซีซัน • ปลอดภัย")
add("Valorant", "VALORANT – Acc G", "valo_g_02", "Pw-ValG-1uN6", "-")

add("Valorant", "VALORANT – Acc H", "valo_h_01", "Pw-ValH-3jL0",
    "TH • Unrated • ไอดีใหม่ • เหมาะฝึก/สำรอง")
add("Valorant", "VALORANT – Acc H", "valo_h_02", "Pw-ValH-7yK8", "สำรอง")

add("Valorant", "VALORANT – Acc I", "valo_i_01", "Pw-ValI-4nV2",
    "TH/SG • Bronze 2 • สกิน 2-3 ชิ้น • เปลี่ยนอีเมลได้")
add("Valorant", "VALORANT – Acc I", "valo_i_02", "Pw-ValI-9aD5", "สำรอง")

# จัดรูปแพลตฟอร์มให้เป็นมาตรฐาน (กันพิมพ์เพี้ยน)
fix_platforms()

print("✅ เติมสต็อกเรียบร้อย • บังคับ 'ว่างทั้งหมด' แล้ว • ค่า Platform เป็นมาตรฐาน • เปิด Admin → Inventory แล้วกดรีเฟรช")
