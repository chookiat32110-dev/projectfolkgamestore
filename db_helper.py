# db_helper.py

import os
import re  # <<< เพิ่ม
import shutil
import sqlite3
from typing import Optional, List, Iterable, Union, Tuple

SQLITE_HEADER = b"SQLite format 3\x00"


def normalize_platform(name: str) -> str:
    n = (name or "").strip().lower()
    if n in ("steam",):
        return "Steam"
    if n in ("ea", "origin"):
        return "EA"
    if n in ("rov", "arena of valor", "aov"):
        return "ROV"
    if n in ("valorant", "riot", "riot games"):
        return "Valorant"
    return (name or "").strip()


def _has_column(conn: sqlite3.Connection, table: str, col: str) -> bool:
    try:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        return any(str(r[1]).lower() == col.lower() for r in rows)
    except Exception:
        return False


class StoreDB:
    def __init__(self, path: str = "folkgamestore.db", users_db_path: str = "users.db"):
        self.path = path
        self.users_db_path = users_db_path
        self._ensure_valid_sqlite_file()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    # ---------- safety ----------
    def _ensure_valid_sqlite_file(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "rb") as f:
                head = f.read(16)
            if head != SQLITE_HEADER:
                bak = self.path + ".bak"
                i = 1
                while os.path.exists(bak):
                    bak = f"{self.path}.bak{i}"
                    i += 1
                shutil.move(self.path, bak)
        except Exception:
            try:
                shutil.move(self.path, self.path + ".bak")
            except Exception:
                pass

    # ---------- schema ----------
    def _init_schema(self):
        # orders
        self.conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            username    TEXT    NOT NULL,
            platform    TEXT    NOT NULL,
            game_title  TEXT    NOT NULL,
            price       REAL    NOT NULL,
            status      TEXT    NOT NULL,
            info        TEXT,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        );
        """)
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(username);")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_user_platform ON orders(username, platform);")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);")

        # inventory (+ migrate)
        self.conn.execute("""
        CREATE TABLE IF NOT EXISTS inventory(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform   TEXT NOT NULL,
            title      TEXT NOT NULL,
            account    TEXT,
            account_user TEXT,
            account_pass TEXT,
            note       TEXT,
            is_sold    INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            sold_at    TEXT,
            sold_order_id INTEGER
        );
        """)
        if not _has_column(self.conn, "inventory", "account_user"):
            self.conn.execute("ALTER TABLE inventory ADD COLUMN account_user TEXT;")
        if not _has_column(self.conn, "inventory", "account_pass"):
            self.conn.execute("ALTER TABLE inventory ADD COLUMN account_pass TEXT;")

        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_inv_platform  ON inventory(platform);")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_inv_available ON inventory(platform,is_sold);")

        # order_slips
        self.conn.execute("""
        CREATE TABLE IF NOT EXISTS order_slips(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            path TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        """)
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_slip_order ON order_slips(order_id);")

        # order_deliveries
        self.conn.execute("""
        CREATE TABLE IF NOT EXISTS order_deliveries(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            payload  TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        """)
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_delivery_order ON order_deliveries(order_id);")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_delivery_user ON order_deliveries(username);")

        # ---------- NEW: catalog ----------
        self.conn.execute("""
        CREATE TABLE IF NOT EXISTS catalog(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category    TEXT NOT NULL,
            title       TEXT NOT NULL,
            price       REAL NOT NULL DEFAULT 0,
            image_path  TEXT,
            stock       INTEGER NOT NULL DEFAULT 0,
            description TEXT,
            created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        """)
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_catalog_cat ON catalog(category);")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_catalog_title ON catalog(title);")

        self.conn.commit()

    # ---------- Orders ----------
    def add_order(self, username: str, platform: str, game_title: str,
                  price: Union[int, float], status: str = "pending",
                  info: Optional[str] = None) -> int:
        platform = normalize_platform(platform)
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO orders (username, platform, game_title, price, status, info)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (username, platform, game_title, float(price), status, info))
        self.conn.commit()
        return cur.lastrowid

    def update_order_status(self, order_id: int, status: str):
        self.conn.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
        self.conn.commit()

    def user_has_orders(self, username: str) -> bool:
        cur = self.conn.execute("SELECT 1 FROM orders WHERE username=? LIMIT 1", (username,))
        return cur.fetchone() is not None

    def get_orders_by_platform(self, username: str, platform: str) -> Iterable[sqlite3.Row]:
        platform = normalize_platform(platform)
        cur = self.conn.execute("""
            SELECT id, created_at, game_title, price, COALESCE(info,'') AS info, status
            FROM orders
            WHERE username=? AND lower(platform)=lower(?)
            ORDER BY datetime(created_at) DESC, id DESC
        """, (username, platform))
        return cur.fetchall()

    def get_recent_orders(self, limit: int = 200) -> Iterable[sqlite3.Row]:
        cur = self.conn.execute("""
            SELECT id, created_at, username, platform, game_title, price, status, COALESCE(info,'') info
            FROM orders
            ORDER BY datetime(created_at) DESC, id DESC
            LIMIT ?
        """, (limit,))
        return cur.fetchall()

    # ---------- Slips ----------
    def save_slip(self, order_id: int, path: str) -> int:
        cur = self.conn.cursor()
        cur.execute("INSERT INTO order_slips (order_id, path) VALUES (?, ?)", (order_id, path))
        self.conn.commit()
        return cur.lastrowid

    def get_slips(self, order_id: int) -> List[str]:
        cur = self.conn.execute("SELECT path FROM order_slips WHERE order_id=? ORDER BY id ASC", (order_id,))
        return [r["path"] for r in cur.fetchall()]

    # ---------- Inventory ----------
    def add_inventory(
        self,
        platform: str,
        title: str,
        account_or_user: str = "",
        note: str = "",
        account_pass: Optional[str] = None
    ) -> int:
        """
        1) legacy: add_inventory(platform, title, account_string, note)
        2) แยกช่อง: add_inventory(platform, title, user, note, account_pass='xxxx')
        """
        platform = normalize_platform(platform)

        acc_user: Optional[str] = None
        acc_pass2: Optional[str] = None
        legacy: str = ""

        if account_pass is None:
            legacy = account_or_user or ""
        else:
            acc_user = (account_or_user or "").strip()
            acc_pass2 = (account_pass or "").strip()
            legacy = (f"ไอดี: {acc_user}\nรหัส: {acc_pass2}").strip()

        cur = self.conn.cursor
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO inventory (platform, title, account, account_user, account_pass, note)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (platform, title, legacy, acc_user, acc_pass2, note))
        self.conn.commit()
        return cur.lastrowid

    def find_available_inventory(self, platform: str, title: str) -> Optional[sqlite3.Row]:
        platform = normalize_platform(platform)
        rows = self.conn.execute(
            "SELECT id, title FROM inventory "
            "WHERE lower(platform)=lower(?) AND is_sold=0 "
            "ORDER BY datetime(created_at) ASC, id ASC",
            (platform,)
        ).fetchall()
        if not rows:
            return None
        exact = [r for r in rows if r["title"].strip().lower() == (title or "").strip().lower()]
        if exact:
            return exact[0]
        t = (title or "").strip().lower()
        contains = [r for r in rows if t and t in r["title"].strip().lower()]
        if contains:
            return contains[0]
        return rows[0]

    def mark_inventory_sold(self, inv_id: int, order_id: int):
        self.conn.execute(
            "UPDATE inventory SET is_sold=1, sold_at=datetime('now','localtime'), sold_order_id=? WHERE id=?",
            (order_id, inv_id)
        )
        self.conn.commit()

    # ---------- Deliveries ----------
    def get_delivery_by_order(self, order_id: int) -> Optional[str]:
        r = self.conn.execute(
            "SELECT payload FROM order_deliveries WHERE order_id=? ORDER BY id DESC LIMIT 1",
            (order_id,)
        ).fetchone()
        return r["payload"] if r else None

    def get_deliveries_for_user_platform(self, username: str, platform: str) -> List[sqlite3.Row]:
        platform = normalize_platform(platform)
        return self.conn.execute("""
            SELECT d.payload, d.created_at, o.id AS order_id
            FROM order_deliveries d
            JOIN orders o ON o.id = d.order_id
            WHERE d.username=? AND lower(o.platform)=lower(?)
            ORDER BY d.created_at DESC, d.id DESC
        """, (username, platform)).fetchall()

    # -------- helper: robust extract user/pass from many formats --------
    @staticmethod
    def _extract_user_pass_from_text(text: str) -> Tuple[str, str]:
        """
        รองรับรูปแบบ:
          - DELIVER:user/pass
          - Account: user/pass
          - ไอดี: user ... / รหัส: pass
          - ID: user / Password: pass
          - บรรทัดเดียว "user/pass"
        """
        t = (text or "").strip()

        # DELIVER: user/pass
        m = re.search(r"(?i)\bDELIVER\s*:\s*([^/\s]+)\s*/\s*(\S+)", t)
        if m:
            return m.group(1).strip(), m.group(2).strip()

        # Account: user/pass
        m = re.search(r"(?i)\bAccount\s*:\s*([^/\s]+)\s*/\s*(\S+)", t)
        if m:
            return m.group(1).strip(), m.group(2).strip()

        # ID / Password (EN)
        mid = re.search(r"(?i)\bID\s*[:：]\s*(\S+)", t)
        mpw = re.search(r"(?i)\bPassword\s*[:：]\s*(\S+)", t)
        if mid and mpw:
            return mid.group(1).strip(), mpw.group(1).strip()

        # ไอดี / รหัส (TH)
        mid = re.search(r"ไอดี\s*[:：]\s*(\S+)", t)
        mpw = re.search(r"(?:รหัส|พาสเวิร์ด|พาสเวิด|พาสเวิร์ดส์|พาสเวิร์ดส|password)\s*[:：]\s*(\S+)", t, flags=re.IGNORECASE)
        if mid and mpw:
            return mid.group(1).strip(), mpw.group(1).strip()

        # บรรทัดเดียวแบบ user/pass
        m = re.search(r"^\s*(\S+)\s*/\s*(\S+)\s*$", t, flags=re.MULTILINE)
        if m:
            return m.group(1).strip(), m.group(2).strip()

        return "", ""

    def _compose_payload(self, inv_row: sqlite3.Row, order_id: int) -> str:
        """
        คืน payload แบบสั้น 2 บรรทัดเท่านั้น:
            ไอดี: <user>
            Password: <pass>
        (ถ้าหาไม่ได้จะเป็น '-')
        """
        user = (inv_row["account_user"] or "").strip() if "account_user" in inv_row.keys() else ""
        pw   = (inv_row["account_pass"] or "").strip() if "account_pass" in inv_row.keys() else ""

        if not (user and pw):
            # พยายามแตกจาก legacy account หรือ note
            user2, pw2 = self._extract_user_pass_from_text(inv_row.get("account", "") if isinstance(inv_row, dict) else (inv_row["account"] or ""))
            if not user and user2:
                user = user2
            if not pw and pw2:
                pw = pw2

        # กันกรณีบางร้านชอบเขียนเป็น "ไอดี: XXX\nรหัส: YYY" ไว้ใน account
        if not (user and pw):
            acc_text = (inv_row["account"] or "")
            # ลองบรรทัด-ต่อ-บรรทัด
            u = re.search(r"ไอดี\s*[:：]\s*(\S+)", acc_text)
            p = re.search(r"(?:รหัส|Password)\s*[:：]\s*(\S+)", acc_text, flags=re.IGNORECASE)
            if u and not user:
                user = u.group(1).strip()
            if p and not pw:
                pw = p.group(1).strip()

        user = user or "-"
        pw   = pw or "-"

        # >>> สองบรรทัดสุดท้ายเท่านั้น <<<
        return f"ไอดี: {user}\nPassword: {pw}"

    def finalize_paid_and_deliver(self, order_id: int, inv_id: int) -> Tuple[bool, Optional[str], Optional[str]]:
        cur = self.conn.cursor()
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS order_deliveries(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    payload  TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
                );
            """)

            od = cur.execute(
                "SELECT id, username, platform, game_title, status FROM orders WHERE id=? LIMIT 1",
                (order_id,)
            ).fetchone()
            if not od:
                return (False, None, "Order not found")

            inv = cur.execute(
                "SELECT id, platform, title, account, account_user, account_pass, note, is_sold "
                "FROM inventory WHERE id=? LIMIT 1",
                (inv_id,)
            ).fetchone()
            if not inv:
                return (False, od["username"], "Inventory not found")

            if normalize_platform(inv["platform"]) != normalize_platform(od["platform"]):
                return (False, od["username"], "Platform mismatch")

            if int(inv["is_sold"]) == 1:
                already = self.get_delivery_by_order(order_id)
                if already:
                    return (True, od["username"], already)
                return (False, od["username"], "Inventory already sold")

            payload_text = self._compose_payload(inv, order_id)

            cur.execute("BEGIN")
            cur.execute(
                "UPDATE inventory SET is_sold=1, sold_at=datetime('now','localtime'), sold_order_id=? WHERE id=?",
                (order_id, inv_id)
            )
            cur.execute("UPDATE orders SET status='paid' WHERE id=?", (order_id,))
            cur.execute(
                "INSERT INTO order_deliveries (order_id, username, payload) VALUES (?, ?, ?)",
                (order_id, od["username"], payload_text)
            )

            # เก็บ summary สั้น ๆ ใน orders.info ไว้ค้นย้อนกลับ (ถ้ามี user/pass)
            parts = payload_text.splitlines()
            short = "-"
            if len(parts) >= 2:
                u = parts[0].split(":", 1)[1].strip() if ":" in parts[0] else ""
                p = parts[1].split(":", 1)[1].strip() if ":" in parts[1] else ""
                if u or p:
                    short = f"{u}/{p}".strip("/")

            cur.execute("""
                UPDATE orders
                   SET info = CASE WHEN info IS NULL OR info='' THEN ?
                                   ELSE info || ' | ' || ?
                              END
                 WHERE id=?;
            """, (f"DELIVER:{short}", f"DELIVER:{short}", order_id))

            self.conn.commit()
            return (True, od["username"], payload_text)

        except Exception as e:
            try:
                self.conn.rollback()
            except Exception:
                pass
            return (False, None, f"DB error: {e}")

    # ---------- NEW: Catalog helpers ----------
    def get_catalog_items(self, category: str, only_in_stock: bool = False) -> List[sqlite3.Row]:
        """
        คืนรายการสินค้าในตาราง catalog ตามหมวดหมู่
        - category: ชื่อหมวด (เช่น 'Steam', 'EA', 'ROV', 'Valorant', 'MARVEL' ฯลฯ)
        - only_in_stock: True = เอาเฉพาะที่ stock > 0
        """
        q = (
            "SELECT title, price, COALESCE(image_path,'') AS image_path, "
            "stock, COALESCE(description,'') AS description "
            "FROM catalog WHERE lower(category)=lower(?) "
        )
        if only_in_stock:
            q += "AND stock > 0 "
        q += "ORDER BY datetime(created_at) DESC, id DESC"
        return self.conn.execute(q, (category,)).fetchall()

    # ---------- Users (optional) ----------
    def get_user(self, username: str):
        try:
            if not self.users_db_path or not os.path.exists(self.users_db_path):
                return None
            uconn = sqlite3.connect(self.users_db_path)
            uconn.row_factory = sqlite3.Row
            row = uconn.execute(
                "SELECT username, avatar FROM users WHERE username=? LIMIT 1",
                (username,)
            ).fetchone()
            uconn.close()
            if not row:
                return None
            return {"avatar": row["avatar"], "display_name": row["username"]}
        except Exception:
            return None

    # ---------- Wipe single user ----------
    def wipe_user_data(self, username: str, delete_slip_files: bool = True):
        if not username:
            return
        cur = self.conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS order_slips(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                path TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS order_deliveries(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                payload  TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            );
        """)

        order_rows = cur.execute("SELECT id FROM orders WHERE username=?", (username,)).fetchall()
        order_ids = [r["id"] for r in order_rows]
        if not order_ids:
            self.conn.commit()
            return

        q_marks = ",".join(["?"] * len(order_ids))

        slip_paths: List[str] = []
        if delete_slip_files:
            slip_rows = cur.execute(
                f"SELECT path FROM order_slips WHERE order_id IN ({q_marks})", order_ids
            ).fetchall()
            slip_paths = [r["path"] for r in slip_rows if r["path"]]

        cur.execute(
            f"UPDATE inventory SET is_sold=0, sold_at=NULL, sold_order_id=NULL "
            f"WHERE sold_order_id IN ({q_marks})",
            order_ids
        )
        cur.execute(f"DELETE FROM order_slips WHERE order_id IN ({q_marks})", order_ids)
        cur.execute(f"DELETE FROM order_deliveries WHERE order_id IN ({q_marks})", order_ids)
        cur.execute("DELETE FROM orders WHERE username=?", (username,))
        self.conn.commit()

        if delete_slip_files and slip_paths:
            for p in slip_paths:
                try:
                    if p and os.path.isfile(p):
                        os.remove(p)
                except Exception:
                    pass

    # ---------- Wipe all data ----------
    def wipe_all_data(self, delete_slip_files: bool = True, slip_dir: str = "slips"):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM orders;")
        cur.execute("DELETE FROM inventory;")
        cur.execute("DELETE FROM order_slips;")
        cur.execute("DELETE FROM order_deliveries;")
        # หมายเหตุ: ไม่ลบ catalog ที่นี่ (ให้ล้างจากฝั่ง Admin ถ้าต้องการ)
        try:
            cur.execute("DELETE FROM sqlite_sequence WHERE name IN ('orders','inventory','order_slips','order_deliveries');")
        except Exception:
            pass
        self.conn.commit()

        try:
            self.conn.execute("VACUUM;")
        except Exception:
            pass

        if delete_slip_files and slip_dir and os.path.isdir(slip_dir):
            for name in os.listdir(slip_dir):
                p = os.path.join(slip_dir, name)
                if os.path.isfile(p):
                    try:
                        os.remove(p)
                    except Exception:
                        pass

    # ---------- close ----------
    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass
