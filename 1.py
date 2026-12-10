from datetime import datetime, timedelta
import csv
from functools import singledispatch
import io
import math
import os
import sqlite3
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Union

try:
    from PIL import Image, ImageDraw, ImageFile, ImageTk
    ImageFile.LOAD_TRUNCATED_IMAGES = True
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

USD_RATE = 41.50

CLIENT_AVATAR_FILES = [
    "avatar_1.jpg",
    "avatar_2.jpg",
    "avatar_3.jpg"
]

AVATAR_CACHE = {}
BANNER_CACHE = {}

CATEGORY_BANNER_FILES = {
    "Тренажерний зал": "banner_gym",
    "Басейн": "banner_pool",
    "Кросфіт": "banner_crossfit",
    "Йога та пілатес": "banner_yoga",
    "Бойові мистецтва": "banner_fight",
}

CATEGORY_COLORS = {
    "Тренажерний зал": "#1B365D",
    "Басейн": "#0F4C81",
    "Кросфіт": "#6B1D2F",
    "Йога та пілатес": "#2E5A44",
    "Бойові мистецтва": "#5C3A21",
    "Груповий фітнес": "#4A2E5D",
}


def _find_local_file(base_or_full_name: str) -> str | None:
    if not base_or_full_name:
        return None
    script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    search_dirs = [script_dir, os.getcwd(), ""]
    extensions = ["", ".jpg", ".png", ".jpeg", ".webp"]
    for d in search_dirs:
        for ext in extensions:
            candidate = os.path.join(d, base_or_full_name + ext) if d else (base_or_full_name + ext)
            if os.path.isfile(candidate):
                return candidate
    return None


def load_avatar_image(filename: str, size=(60, 60), blob_bytes: bytes = None):
    if not HAS_PIL:
        return None
    if blob_bytes:
        try:
            stream = io.BytesIO(blob_bytes)
            img = Image.open(stream).convert("RGB")
            img = img.resize(size, Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(img)
        except Exception:
            pass
    full_path = _find_local_file(filename)
    if not full_path:
        return None
    cache_key = f"{full_path}_{size[0]}x{size[1]}"
    if cache_key in AVATAR_CACHE:
        return AVATAR_CACHE[cache_key]
    try:
        with open(full_path, "rb") as f:
            img_bytes = f.read()
        stream = io.BytesIO(img_bytes)
        img = Image.open(stream).convert("RGB")
        img = img.resize(size, Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(img)
        AVATAR_CACHE[cache_key] = photo
        return photo
    except Exception:
        return None


def get_category_banner_image(category: str, width=220, height=440):
    if not HAS_PIL:
        return None
    base_name = CATEGORY_BANNER_FILES.get(category)
    if base_name:
        found_path = _find_local_file(base_name)
        if found_path:
            cache_key = f"{found_path}_{width}x{height}"
            if cache_key in BANNER_CACHE:
                return BANNER_CACHE[cache_key]
            try:
                img = Image.open(found_path).convert("RGB")
                img = img.resize((width, height), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                BANNER_CACHE[cache_key] = photo
                return photo
            except Exception:
                pass
    color = CATEGORY_COLORS.get(category, "#154332")
    img = Image.new("RGB", (width, height), color=color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, width - 10, height - 10], outline="#E2E8F0", width=3)
    draw.rectangle([15, 15, width - 15, height - 15], outline="#E2E8F0", width=1)
    draw.text((width // 2, height // 2 - 20), "АБОНЕМЕНТ КЛУБУ", fill="#FFFFFF", anchor="mm")
    draw.text((width // 2, height // 2 + 10), f"Напрям: {category}", fill="#CBD5E0", anchor="mm")
    return ImageTk.PhotoImage(img)


@singledispatch
def process_club_item(data):
    raise TypeError(f"[Помилка]: Непідтримуваний тип запиту: {type(data).__name__}")


@process_club_item.register(int)
def _(data: int) -> str:
    return f"[Режим ID (int)]: Знайдено клубну картку або абонемент #{data}."


@process_club_item.register(str)
def _(data: str) -> str:
    clean_str = data.strip()
    return f"[Текстовий режим (str)]: Пошук за фільтром '{clean_str.upper()}', довжина: {len(clean_str)} симв."


@process_club_item.register(list)
def _(data: list) -> str:
    if not data:
        return "[Пакетний режим (list)]: Переданий список порожній!"
    return f"[Пакетний режим (list)]: Пакетна обробка {len(data)} об'єктів у системі: {data}"


def calculate_membership_cost(*args: Union[int, float]) -> float:
    if len(args) == 0:
        raise ValueError("Необхідно передати хоча б один параметр розрахунку!")
    for arg in args:
        if not isinstance(arg, (int, float)):
            raise TypeError(f"Параметр '{arg}' має бути числом!")
        if arg < 0:
            raise ValueError(f"Значення '{arg}' не може бути від'ємним!")
    if len(args) == 1:
        return args[0] * 150.0
    elif len(args) == 2:
        return args[0] * args[1]
    elif len(args) == 3:
        base_sum = args[0] * args[1]
        return base_sum - (base_sum * args[2])
    else:
        raise ValueError("Підтримується від 1 до 3 параметрів включно.")


def parse_user_input(text: str):
    text = text.strip()
    if "," in text:
        return [item.strip() for item in text.split(",") if item.strip()]
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return text
class Facility:
    def __init__(self, address: str, floors: int, area: float):
        self.address = address
        self.floors = floors
        self.area = area

    def get_info(self) -> str:
        return f"[Філія клубу] Адреса: {self.address} | Поверхів: {self.floors} | Площа: {self.area} м²"


class GymHall(Facility):
    def __init__(self, address: str, floors: int, area: float, hall_num: int, zone_type: str, capacity: int):
        super().__init__(address, floors, area)
        self.hall_num = hall_num
        self.zone_type = zone_type
        self.capacity = capacity

    def get_info(self) -> str:
        return (
            f"[Зал №{self.hall_num}] {self.address} | "
            f"Зона: {self.zone_type} | Площа: {self.area} м² | Місткість: {self.capacity} осіб"
        )


class ClubEquipment:
    def __init__(self, brand: str, model: str, serial_number: str):
        self.brand = brand
        self.model = model
        self.serial_number = serial_number

    def get_info(self) -> str:
        return f"[Тренажер/Обладнання] {self.brand} {self.model} (S/N: {self.serial_number})"


class SmartTerminal(ClubEquipment):
    def __init__(self, brand: str, model: str, serial_number: str, os_name: str, terminal_ip: str):
        super().__init__(brand, model, serial_number)
        self.os_name = os_name
        self.terminal_ip = terminal_ip

    def get_info(self) -> str:
        return (
            f"[Турнікет/Термінал] {self.brand} {self.model} ({self.os_name}) | "
            f"IP: {self.terminal_ip} | S/N: {self.serial_number}"
        )


class MembershipPlan:
    def __init__(self, plan_id: int, title: str, trainer: str, duration_days: int,
                 category: str = "Тренажерний зал", description: str = "",
                 is_active: bool = True, price: int = 1200, daily_penalty: float = 50.0):
        self.plan_id = int(plan_id)
        self.title = title
        self.trainer = trainer
        self.duration_days = int(duration_days)
        self.category = category
        self.description = description or f"Абонемент '{title}' (Тренер: {trainer})."
        self.is_active = bool(is_active)
        self.price = int(price)
        self.daily_penalty = float(daily_penalty)


class Client:
    def __init__(self, client_id: int, name: str, phone: str, email: str = "",
                 is_blocked: bool = False, avatar_file: str = None,
                 birth_date: str = "01.01.2000", photo_blob: bytes = None, password: str = "1234"):
        self.client_id = int(client_id)
        self.name = name
        self.phone = phone
        self.email = email or f"{name.lower().replace(' ', '.')}@sportclub.ua"
        self.is_blocked = bool(is_blocked)
        self.avatar_file = avatar_file or CLIENT_AVATAR_FILES[(self.client_id - 1) % len(CLIENT_AVATAR_FILES)]
        self.birth_date = birth_date
        self.photo_blob = photo_blob
        self.password = password or "1234"


class SubscriptionRecord:
    def __init__(self, record_id: int, plan: MembershipPlan, client: Client,
                 start_date: datetime = None, end_date: datetime = None,
                 is_closed: bool = False, penalty_paid: bool = False,
                 close_date: str = "", visits_count: int = 12):
        self.record_id = int(record_id)
        self.plan = plan
        self.client = client
        self.start_date = start_date or datetime.now()
        self.end_date = end_date or (self.start_date + timedelta(days=plan.duration_days))
        self.is_closed = bool(is_closed)
        self.penalty_paid = bool(penalty_paid)
        self.close_date = close_date
        self.visits_count = int(visits_count)

    def get_overdue_days(self) -> int:
        now = datetime.now()
        if now > self.end_date:
            return (now - self.end_date).days
        return 0

    def calculate_penalty(self) -> int:
        if self.penalty_paid:
            return 0
        return int(self.get_overdue_days() * self.plan.daily_penalty)


class SportClubDataModule:
    def __init__(self, db_path: str = "sportclub_system.db"):
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._init_schema()

    def _init_schema(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS MembershipPlans (
                plan_id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                trainer TEXT NOT NULL,
                duration_days INTEGER NOT NULL,
                category TEXT NOT NULL,
                description TEXT,
                is_active INTEGER DEFAULT 1,
                price INTEGER DEFAULT 1200,
                daily_penalty REAL DEFAULT 50.0
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Clients (
                client_id INTEGER PRIMARY KEY,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT,
                birth_date TEXT,
                is_blocked INTEGER DEFAULT 0,
                avatar_file TEXT,
                photo_blob BLOB,
                password TEXT DEFAULT '1234'
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Subscriptions (
                sub_id INTEGER PRIMARY KEY,
                plan_id INTEGER NOT NULL,
                client_id INTEGER NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                visits_count INTEGER DEFAULT 12,
                close_date TEXT DEFAULT '',
                is_closed INTEGER DEFAULT 0,
                penalty_paid INTEGER DEFAULT 0,
                FOREIGN KEY (plan_id) REFERENCES MembershipPlans(plan_id) ON DELETE CASCADE,
                FOREIGN KEY (client_id) REFERENCES Clients(client_id) ON DELETE CASCADE
            )
        """)
        self.conn.commit()

    def is_empty(self) -> bool:
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM MembershipPlans")
        return cur.fetchone()[0] == 0

    def save_plan(self, p: MembershipPlan):
        self.conn.execute("""
            INSERT OR REPLACE INTO MembershipPlans
            (plan_id, title, trainer, duration_days, category, description, is_active, price, daily_penalty)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (p.plan_id, p.title, p.trainer, p.duration_days, p.category,
              p.description, int(p.is_active), p.price, p.daily_penalty))
        self.conn.commit()

    def delete_plan(self, plan_id: int):
        self.conn.execute("DELETE FROM MembershipPlans WHERE plan_id = ?", (int(plan_id),))
        self.conn.commit()

    def save_client(self, c: Client):
        self.conn.execute("""
            INSERT OR REPLACE INTO Clients
            (client_id, full_name, phone, email, birth_date, is_blocked, avatar_file, photo_blob, password)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (c.client_id, c.name, c.phone, c.email, c.birth_date,
              int(c.is_blocked), c.avatar_file, c.photo_blob, c.password))
        self.conn.commit()

    def update_client_photo_blob(self, client_id: int, blob_bytes: bytes):
        self.conn.execute("UPDATE Clients SET photo_blob = ? WHERE client_id = ?", (blob_bytes, int(client_id)))
        self.conn.commit()

    def save_subscription(self, rec: SubscriptionRecord):
        self.conn.execute("""
            INSERT OR REPLACE INTO Subscriptions
            (sub_id, plan_id, client_id, start_date, end_date, visits_count, close_date, is_closed, penalty_paid)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            rec.record_id,
            rec.plan.plan_id,
            rec.client.client_id,
            rec.start_date.strftime("%Y-%m-%d %H:%M:%S"),
            rec.end_date.strftime("%Y-%m-%d %H:%M:%S"),
            rec.visits_count,
            rec.close_date,
            int(rec.is_closed),
            int(rec.penalty_paid),
        ))
        self.conn.commit()

    def load_plans(self) -> list[MembershipPlan]:
        rows = self.conn.execute(
            "SELECT plan_id, title, trainer, duration_days, category, description, is_active, price, daily_penalty "
            "FROM MembershipPlans ORDER BY category, title"
        ).fetchall()
        return [MembershipPlan(r[0], r[1], r[2], r[3], r[4], r[5], bool(r[6]), r[7], r[8]) for r in rows]

    def load_clients(self) -> list[Client]:
        rows = self.conn.execute(
            "SELECT client_id, full_name, phone, email, birth_date, is_blocked, avatar_file, photo_blob, password "
            "FROM Clients ORDER BY client_id"
        ).fetchall()
        return [
            Client(r[0], r[1], r[2], r[3], bool(r[5]), r[6], r[4] or "01.01.2000", r[7], r[8] or "1234")
            for r in rows
        ]

    def load_subscriptions(self, plans_map: dict[int, MembershipPlan], clients_map: dict[int, Client]) -> list[SubscriptionRecord]:
        rows = self.conn.execute("""
            SELECT sub_id, plan_id, client_id, start_date, end_date, visits_count, close_date, is_closed, penalty_paid
            FROM Subscriptions ORDER BY sub_id
        """).fetchall()
        records = []
        for r in rows:
            p = plans_map.get(r[1])
            cl = clients_map.get(r[2])
            if p and cl:
                st = datetime.strptime(r[3], "%Y-%m-%d %H:%M:%S")
                en = datetime.strptime(r[4], "%Y-%m-%d %H:%M:%S")
                records.append(SubscriptionRecord(r[0], p, cl, st, en, bool(r[7]), bool(r[8]), r[6] or "", r[5]))
        return records

    def get_subscriptions_lookup_rows(self) -> list[tuple]:
        query = """
            SELECT
                S.sub_id,
                P.title,
                C.full_name,
                substr(S.start_date, 1, 10),
                substr(S.end_date, 1, 10),
                S.visits_count,
                CASE WHEN S.close_date = '' THEN '-' ELSE S.close_date END,
                CASE WHEN S.is_closed = 1 THEN 'Закрито' ELSE 'Активний' END
            FROM Subscriptions S
            INNER JOIN MembershipPlans P ON S.plan_id = P.plan_id
            INNER JOIN Clients C ON S.client_id = C.client_id
            ORDER BY S.sub_id DESC
        """
        return self.conn.execute(query).fetchall()

    class SportClub:
        def __init__(self, name: str, db_module: SportClubDataModule):
            self.name = name
            self.dm = db_module
            self._plans: list[MembershipPlan] = []
            self._clients: list[Client] = []
            self._records: list[SubscriptionRecord] = []
            self._record_counter = 1
            self.wallet_balance = 15000.0
            self.currency = "UAH"
            self.payment_history = []

            self.facilities: list[Facility] = [
                Facility("вул. Спортивна, 10 (Центральний комплекс)", 3, 2400.0),
                GymHall("вул. Спортивна, 10", 1, 650.0, 1, "Тренажерна та кардіо-зона", 60),
                GymHall("вул. Спортивна, 10", 2, 420.0, 2, "Олімпійський басейн (25 м)", 30),
            ]

            self.equipment: list[ClubEquipment] = [
                ClubEquipment("Technogym", "Excite Run 1000", "TG-90412"),
                SmartTerminal("Hikvision", "FaceID Turnstile Pro", "HK-33108", "Embedded Linux", "192.168.1.45"),
                SmartTerminal("Zebra", "RFID Card Reader DS22", "ZBR-77410", "RTOS", "192.168.1.46"),
            ]

            self.equipment_store = [
                MembershipPlan(901, "VIP Річний Безліміт + SPA", "Олександр Коваль", 365, "Басейн",
                               "Повний доступ до всіх зон клубу, басейну, сауни та персонального супроводу протягом 12 місяців.",
                               price=14500),
                MembershipPlan(902, "Кросфіт Інтенсив (3 місяці)", "Марина Бойко", 90, "Кросфіт",
                               "Високоінтенсивні функціональні тренування у міні-групах під контролем сертифікованого тренера.",
                               price=3800),
                MembershipPlan(903, "Ранковий Фітнес + Йога", "Ірина Ткаченко", 30, "Йога та пілатес",
                               "Відвідування залів групових програм та йоги у ранкові години (07:00 - 13:00).",
                               price=1400),
            ]

        def sync_from_db(self):
            self._plans = self.dm.load_plans()
            self._clients = self.dm.load_clients()
            p_map = {p.plan_id: p for p in self._plans}
            c_map = {c.client_id: c for c in self._clients}
            self._records = self.dm.load_subscriptions(p_map, c_map)
            self._record_counter = max([r.record_id for r in self._records] or [0]) + 1

        def add_plan(self, plan: MembershipPlan):
            self._plans.append(plan)
            self.dm.save_plan(plan)

        def remove_plan(self, plan: MembershipPlan):
            self._plans.remove(plan)
            self.dm.delete_plan(plan.plan_id)

        def register_client(self, client: Client):
            self._clients.append(client)
            self.dm.save_client(client)

        def cycle_client_avatar(self, client_id: int) -> tuple[bool, str]:
            c = next((x for x in self._clients if x.client_id == int(client_id)), None)
            if not c:
                return False, "Клієнта не знайдено."
            c.photo_blob = None
            if c.avatar_file in CLIENT_AVATAR_FILES:
                next_idx = (CLIENT_AVATAR_FILES.index(c.avatar_file) + 1) % len(CLIENT_AVATAR_FILES)
            else:
                next_idx = 0
            c.avatar_file = CLIENT_AVATAR_FILES[next_idx]
            self.dm.save_client(c)
            return True, f"Фото змінено на: {c.avatar_file}"

        def calculate_statistics(self) -> dict:
            total = len(self._plans)
            avail = sum(1 for p in self._plans if p.is_active)
            overdue = sum(1 for r in self._records if r.calculate_penalty() > 0 and not r.is_closed)
            return {
                "total_plans": total,
                "available_plans": avail,
                "active_subs": len(self.get_active_subscriptions()),
                "overdue_subs": overdue,
            }

        def get_polymorphic_infrastructure_report(self) -> str:
            lines = ["=== КОМПЛЕКСИ ТА ТРЕНУВАЛЬНІ ЗАЛИ КЛУБУ ==="]
            for f in self.facilities:
                lines.append("  " + f.get_info())
            lines.append("\n=== ОБЛАДНАННЯ ТА СИСТЕМИ КОНТРОЛЮ ДОСТУПУ ===")
            for eq in self.equipment:
                lines.append("  " + eq.get_info())
            return "\n".join(lines)

        def issue_subscription(self, plan_id: int, client_id: int, simulate_days_ago: int = 0,
                               visits_count: int = 12) -> tuple[bool, str]:
            p = next((x for x in self._plans if x.plan_id == int(plan_id)), None)
            c = next((x for x in self._clients if x.client_id == int(client_id)), None)
            if not p:
                return False, "Тарифний план з таким ID не знайдено."
            if not p.is_active:
                return False, "Цей тарифний план наразі призупинено."
            if not c:
                return False, "Клієнта з таким ID не знайдено."
            if c.is_blocked:
                return False, f"Клієнт {c.name} заблокований! Оформлення заборонено."

            st = datetime.now() - timedelta(days=simulate_days_ago)
            en = st + timedelta(days=p.duration_days)
            record = SubscriptionRecord(self._record_counter, p, c, start_date=st, end_date=en,
                                        visits_count=visits_count)
            self._records.append(record)
            self._record_counter += 1

            add_amount = p.price if self.currency == "UAH" else round(p.price / USD_RATE, 2)
            self.wallet_balance += add_amount
            self.payment_history.append({
                "date": datetime.now().strftime("%d.%m.%Y %H:%M"),
                "client": c.name,
                "plan": p.title,
                "amount": f"+{add_amount} {self.currency}",
                "type": "Абонемент",
            })
            self.dm.save_subscription(record)
            return True, f"Абонемент '{p.title}' оформлено для {c.name} (діє до {en.strftime('%d.%m.%Y')})!"

        def close_subscription(self, record_id: int) -> tuple[bool, str, int]:
            target_id = int(record_id)
            for rec in self._records:
                if rec.record_id == target_id and not rec.is_closed:
                    penalty = rec.calculate_penalty()
                    rec.is_closed = True
                    rec.close_date = datetime.now().strftime("%d.%m.%Y")
                    self.dm.save_subscription(rec)
                    if penalty > 0 and not rec.penalty_paid:
                        rec.penalty_paid = True
                        self.dm.save_subscription(rec)
                        add_amount = penalty if self.currency == "UAH" else round(penalty / USD_RATE, 2)
                        self.wallet_balance += add_amount
                        self.payment_history.append({
                            "date": datetime.now().strftime("%d.%m.%Y %H:%M"),
                            "client": rec.client.name,
                            "plan": rec.plan.title,
                            "amount": f"+{add_amount} {self.currency}",
                            "type": "Пеня",
                        })
                        return True, f"Абонемент закрито. Пеню {penalty} грн зараховано в касу!", penalty
                    return True, f"Абонемент '{rec.plan.title}' успішно закрито.", 0
            return False, "Активного запису абонемента не знайдено.", 0

        def convert_wallet_currency(self):
            if self.currency == "UAH":
                self.wallet_balance = round(self.wallet_balance / USD_RATE, 2)
                self.currency = "USD"
                return True, f"Баланс каси конвертовано в USD за курсом {USD_RATE} грн/$"
            else:
                self.wallet_balance = round(self.wallet_balance * USD_RATE, 2)
                self.currency = "UAH"
                return True, f"Баланс каси конвертовано в UAH за курсом {USD_RATE} грн/$"

        def toggle_client_block(self, client_id: int) -> tuple[bool, str]:
            c = next((x for x in self._clients if x.client_id == int(client_id)), None)
            if not c:
                return False, "Клієнта не знайдено."
            c.is_blocked = not c.is_blocked
            self.dm.save_client(c)
            status = "заблоковано" if c.is_blocked else "розблоковано"
            return True, f"Клієнта {c.name} успішно {status}."

        def get_active_subscriptions(self) -> list[SubscriptionRecord]:
            return [r for r in self._records if not r.is_closed]

        def get_client_subscriptions(self, client_id: int) -> list[SubscriptionRecord]:
            return [r for r in self._records if r.client.client_id == int(client_id) and not r.is_closed]

        def __iter__(self):
            return iter(self._plans)

    class AuthDialog(tk.Toplevel):
        def __init__(self, parent, club: SportClub):
            super().__init__(parent)
            self.club = club
            self.title("Авторизація — ІС «SportClub»")
            self.geometry("460x470")
            self.resizable(False, False)
            self.transient(parent)
            self.grab_set()
            self.protocol("WM_DELETE_WINDOW", self._on_close)

            self.result_role = None
            self.result_client_id = None
            self.configure(bg="#F9F8F6", padx=25, pady=20)

            tk.Label(self, text="ІС «SportClub»", font=("Segoe UI", 18, "bold"), bg="#F9F8F6", fg="#154332").pack()
            tk.Label(self, text="Система управління спортивним клубом", font=("Segoe UI", 9), bg="#F9F8F6",
                     fg="#718096").pack(pady=(0, 15))

            nb = ttk.Notebook(self)
            nb.pack(fill="both", expand=True)

            tab_client = tk.Frame(nb, bg="#FFFFFF", padx=18, pady=15)
            nb.add(tab_client, text="Клієнт")

            tk.Label(tab_client, text="Оберіть профіль клієнта:", font=("Segoe UI", 9, "bold"), bg="#FFFFFF").pack(
                anchor="w")
            clients_vals = [f"{c.client_id}: {c.name}" for c in self.club._clients]
            self.cb_login_client = ttk.Combobox(tab_client, values=clients_vals, state="readonly")
            self.cb_login_client.pack(fill="x", pady=(4, 10))
            if clients_vals:
                self.cb_login_client.current(0)

            tk.Label(tab_client, text="Пароль (за замовчуванням: 1234):", font=("Segoe UI", 9, "bold"),
                     bg="#FFFFFF").pack(anchor="w")
            self.ent_client_pass = ttk.Entry(tab_client, show="*")
            self.ent_client_pass.insert(0, "1234")
            self.ent_client_pass.pack(fill="x", pady=(4, 15))
            ttk.Button(tab_client, text="Увійти як Клієнт", style="Accent.TButton", command=self._login_client).pack(
                fill="x", pady=4)

            tab_admin = tk.Frame(nb, bg="#FFFFFF", padx=18, pady=15)
            nb.add(tab_admin, text="Адміністратор")

            tk.Label(tab_admin, text="Логін адміністратора:", font=("Segoe UI", 9, "bold"), bg="#FFFFFF").pack(
                anchor="w")
            self.ent_admin_login = ttk.Entry(tab_admin)
            self.ent_admin_login.insert(0, "admin")
            self.ent_admin_login.pack(fill="x", pady=(4, 10))

            tk.Label(tab_admin, text="Пароль (admin):", font=("Segoe UI", 9, "bold"), bg="#FFFFFF").pack(anchor="w")
            self.ent_admin_pass = ttk.Entry(tab_admin, show="*")
            self.ent_admin_pass.insert(0, "admin")
            self.ent_admin_pass.pack(fill="x", pady=(4, 15))
            ttk.Button(tab_admin, text="Увійти як Адміністратор", style="Accent.TButton",
                       command=self._login_admin).pack(fill="x", pady=4)

            guest_bar = tk.Frame(self, bg="#F9F8F6")
            guest_bar.pack(fill="x", pady=(12, 0))
            ttk.Button(guest_bar, text="Продовжити як Гість (перегляд тарифів)", command=self._login_guest).pack(
                fill="x")

        def _login_client(self):
            val = self.cb_login_client.get()
            if not val:
                return messagebox.showwarning("Увага", "Оберіть клієнта зі списку!", parent=self)
            c_id = int(val.split(":")[0])
            client = next((x for x in self.club._clients if x.client_id == c_id), None)
            pwd = self.ent_client_pass.get().strip()
            if not client or pwd != client.password:
                return messagebox.showerror("Помилка", "Невірний пароль!", parent=self)
            if client.is_blocked:
                return messagebox.showerror("Доступ заборонено", f"Клубну картку {client.name} заблоковано!",
                                            parent=self)
            self.result_role = "Клієнт"
            self.result_client_id = client.client_id
            self.destroy()

        def _login_admin(self):
            if self.ent_admin_login.get().strip() == "admin" and self.ent_admin_pass.get().strip() == "admin":
                self.result_role = "Адміністратор"
                self.destroy()
            else:
                messagebox.showerror("Помилка", "Невірний логін або пароль адміністратора!", parent=self)

        def _login_guest(self):
            self.result_role = "Гість"
            self.destroy()

        def _on_close(self):
            if not self.result_role:
                self.result_role = "Гість"
            self.destroy()

            class SportClubApp:
                def __init__(self, root: tk.Tk, club: SportClub):
                    self.root = root
                    self.club = club
                    self.root.title("SportClub / СПОРТИВНИЙ КЛУБ — ІНФОРМАЦІЙНА СИСТЕМА")
                    self.root.geometry("1240x800")

                    self.current_theme = tk.StringVar(value="Світла")
                    self.current_role = tk.StringVar(value="Гість")
                    self.active_client_id = tk.IntVar(value=1)
                    self.category_filter_var = tk.StringVar(value="Усі напрями")

                    self.themes = {
                        "Світла": {
                            "bg": "#F9F8F6", "sidebar_bg": "#F2EFF0", "card_bg": "#FFFFFF",
                            "fg": "#1A202C", "text_secondary": "#718096", "accent": "#154332",
                            "accent_active": "#1E5E46", "tree_bg": "#FFFFFF", "tree_fg": "#2D3748",
                            "tree_head_bg": "#F2EFF0", "tree_select_bg": "#E2E8F0", "tree_select_fg": "#1A202C",
                        },
                        "Темна": {
                            "bg": "#121212", "sidebar_bg": "#1E1E1E", "card_bg": "#252526",
                            "fg": "#E0E0E0", "text_secondary": "#A0A0A0", "accent": "#2D6A4F",
                            "accent_active": "#40916C", "tree_bg": "#1E1E1E", "tree_fg": "#E0E0E0",
                            "tree_head_bg": "#2D2D2D", "tree_select_bg": "#3A3A3C", "tree_select_fg": "#FFFFFF",
                        }
                    }

                    self.top_bar = tk.Frame(root, padx=25, pady=12)
                    self.top_bar.pack(fill="x")
                    self.lbl_logo = tk.Label(self.top_bar, text="SportClub", font=("Segoe UI", 15, "bold"))
                    self.lbl_logo.pack(side="left")

                    self.user_bar = tk.Frame(self.top_bar)
                    self.user_bar.pack(side="right")
                    self.lbl_active_user = tk.Label(self.user_bar, text="", font=("Segoe UI", 9, "bold"))
                    self.lbl_active_user.pack(side="left", padx=(0, 12))
                    ttk.Button(self.user_bar, text="Змінити акаунт / Увійти", command=self.prompt_authentication).pack(
                        side="right")

                    self.container = tk.Frame(root)
                    self.container.pack(fill="both", expand=True)

                    self.sidebar = tk.Frame(self.container, width=240, padx=15, pady=20)
                    self.sidebar.pack(side="left", fill="y")
                    self.sidebar.pack_propagate(False)

                    self.main_content = tk.Frame(self.container, padx=25, pady=15)
                    self.main_content.pack(side="right", fill="both", expand=True)

                    self.pages = {k: tk.Frame(self.main_content) for k in ["plans", "clients", "subs", "db_explorer"]}
                    self._setup_plans_page()
                    self._setup_clients_page()
                    self._setup_subs_page()
                    self._setup_db_explorer_page()
                    self._apply_theme()

                def prompt_authentication(self):
                    self.root.update_idletasks()
                    auth = AuthDialog(self.root, self.club)
                    self.root.wait_window(auth)
                    role = auth.result_role or "Гість"
                    self.current_role.set(role)
                    if auth.result_client_id:
                        self.active_client_id.set(auth.result_client_id)
                    self.lbl_active_user.config(text=f"Режим: {role}")
                    self._setup_sidebar()
                    self.show_page("plans")
                    self.refresh_all()

                def _apply_theme(self):
                    t = self.themes[self.current_theme.get()]
                    self.root.configure(bg=t["bg"])
                    self.top_bar.configure(bg=t["bg"])
                    self.user_bar.configure(bg=t["bg"])
                    self.lbl_logo.configure(bg=t["bg"], fg=t["accent"])
                    self.lbl_active_user.configure(bg=t["bg"], fg=t["fg"])
                    self.container.configure(bg=t["bg"])
                    self.sidebar.configure(bg=t["sidebar_bg"])
                    self.main_content.configure(bg=t["bg"])
                    for p in self.pages.values():
                        p.configure(bg=t["bg"])
                    self._setup_sidebar()

                def _setup_sidebar(self):
                    for w in self.sidebar.winfo_children():
                        w.destroy()
                    t = self.themes[self.current_theme.get()]
                    role = self.current_role.get()

                    nav = [("Каталог абонементів", "plans")]
                    if role == "Адміністратор":
                        nav += [
                            ("Клієнти клубу", "clients"),
                            ("Активні підписки", "subs"),
                            ("База даних SQLite (JOIN)", "db_explorer"),
                        ]
                    for text, key in nav:
                        tk.Button(
                            self.sidebar, text=text, font=("Segoe UI", 10), bg=t["sidebar_bg"],
                            fg=t["fg"], bd=0, anchor="w", command=lambda k=key: self.show_page(k)
                        ).pack(fill="x", pady=4, ipady=6)

                def show_page(self, key: str):
                    for p in self.pages.values():
                        p.pack_forget()
                    self.pages[key].pack(fill="both", expand=True)

                def refresh_all(self):
                    self.refresh_plans()
                    self.refresh_clients()
                    self.refresh_subs()
                    self.refresh_db_explorer()

                def _setup_plans_page(self):
                    p = self.pages["plans"]
                    tk.Label(p, text="Тарифні плани та абонементи", font=("Segoe UI", 18, "bold")).pack(anchor="w",
                                                                                                        pady=(0, 10))
                    self.lbl_stats = tk.Label(p, text="", font=("Segoe UI", 9), bd=1, relief="solid")
                    self.lbl_stats.pack(fill="x", pady=(0, 10), ipadx=10, ipady=6)

                    cols = ("id", "category", "title", "trainer", "days", "price")
                    self.tree_plans = ttk.Treeview(p, columns=cols, show="headings")
                    for c, h, w in [
                        ("id", "ID", 50), ("category", "Напрям", 150), ("title", "Назва абонемента", 260),
                        ("trainer", "Тренер", 180), ("days", "Днів", 70), ("price", "Ціна (грн)", 90)
                    ]:
                        self.tree_plans.heading(c, text=h)
                        self.tree_plans.column(c, width=w, anchor="center" if c in ["id", "days", "price"] else "w")
                    self.tree_plans.pack(fill="both", expand=True)

                def refresh_plans(self):
                    self.tree_plans.delete(*self.tree_plans.get_children())
                    for pl in self.club:
                        self.tree_plans.insert("", "end",
                                               values=(pl.plan_id, pl.category, pl.title, pl.trainer, pl.duration_days,
                                                       pl.price))
                    s = self.club.calculate_statistics()
                    self.lbl_stats.config(
                        text=f"Усього тарифів: {s['total_plans']} | Доступних: {s['available_plans']} | "
                             f"Активних абонементів: {s['active_subs']} | Прострочено: {s['overdue_subs']}"
                    )

                def _setup_clients_page(self):
                    p = self.pages["clients"]
                    tk.Label(p, text="База клієнтів клубу", font=("Segoe UI", 18, "bold")).pack(anchor="w",
                                                                                                pady=(0, 10))
                    cols = ("id", "name", "phone", "email", "status")
                    self.tree_clients = ttk.Treeview(p, columns=cols, show="headings")
                    for c, h, w in [("id", "ID", 50), ("name", "ПІБ Клієнта", 220), ("phone", "Телефон", 140),
                                    ("email", "Email", 200), ("status", "Статус", 110)]:
                        self.tree_clients.heading(c, text=h)
                        self.tree_clients.column(c, width=w, anchor="center" if c in ["id", "status"] else "w")
                    self.tree_clients.pack(fill="both", expand=True)

                def refresh_clients(self):
                    self.tree_clients.delete(*self.tree_clients.get_children())
                    for c in self.club._clients:
                        st = "Заблоковано" if c.is_blocked else "Активний"
                        self.tree_clients.insert("", "end", values=(c.client_id, c.name, c.phone, c.email, st))

                def _setup_subs_page(self):
                    p = self.pages["subs"]
                    tk.Label(p, text="Журнал оформлених абонементів", font=("Segoe UI", 18, "bold")).pack(anchor="w",
                                                                                                          pady=(0, 10))
                    cols = ("rec_id", "plan", "client", "end_date", "overdue", "penalty")
                    self.tree_subs = ttk.Treeview(p, columns=cols, show="headings")
                    for c, h, w in [
                        ("rec_id", "ID", 50), ("plan", "Абонемент", 230), ("client", "Клієнт", 190),
                        ("end_date", "Діє до", 110), ("overdue", "Прострочення", 100), ("penalty", "Пеня (грн)", 100)
                    ]:
                        self.tree_subs.heading(c, text=h)
                        self.tree_subs.column(c, width=w, anchor="center" if c not in ["plan", "client"] else "w")
                    self.tree_subs.pack(fill="both", expand=True)

                def refresh_subs(self):
                    self.tree_subs.delete(*self.tree_subs.get_children())
                    for rec in self.club.get_active_subscriptions():
                        ov = rec.get_overdue_days()
                        pen = rec.calculate_penalty()
                        self.tree_subs.insert("", "end", values=(
                            rec.record_id, rec.plan.title, rec.client.name,
                            rec.end_date.strftime("%d.%m.%Y"), f"{ov} дн" if ov > 0 else "Активний", f"{pen} грн"
                        ))

                def _setup_db_explorer_page(self):
                    p = self.pages["db_explorer"]
                    tk.Label(p, text="Зведена вибірка БД SQLite (INNER JOIN)", font=("Segoe UI", 16, "bold")).pack(
                        anchor="w", pady=(0, 10))
                    cols = ("sid", "plan", "client", "st", "en", "vis", "cl", "status")
                    self.db_tree_subs = ttk.Treeview(p, columns=cols, show="headings")
                    for c, h, w in [
                        ("sid", "ID", 45), ("plan", "Абонемент", 200), ("client", "Клієнт", 180),
                        ("st", "Початок", 95), ("en", "Кінець", 95), ("vis", "Візитів", 65),
                        ("cl", "Закрито", 90), ("status", "Статус", 90)
                    ]:
                        self.db_tree_subs.heading(c, text=h)
                        self.db_tree_subs.column(c, width=w, anchor="center" if c not in ["plan", "client"] else "w")
                    self.db_tree_subs.pack(fill="both", expand=True)

                def refresh_db_explorer(self):
                    self.db_tree_subs.delete(*self.db_tree_subs.get_children())
                    for row in self.club.dm.get_subscriptions_lookup_rows():
                        self.db_tree_subs.insert("", "end", values=row)

            if __name__ == "__main__":
                db_module = SportClubDataModule("sportclub_system.db")
                club = SportClub("Olympic SportClub", db_module)

                if db_module.is_empty():
                    initial_plans = [
                        (101, "Базовий Тренажерний Зал (30 днів)", "Олександр Коваль", 30, "Тренажерний зал",
                         "Необмежений доступ до тренажерного залу та кардіо-зони з 07:00 до 22:00.", True, 1100, 50.0),
                        (102, "Басейн + Сауна (12 відвідувань)", "Олена Савченко", 45, "Басейн",
                         "12 відвідувань 25-метрового басейну та фінської сауни протягом 45 днів.", True, 1600, 50.0),
                        (103, "Кросфіт Про (Безліміт)", "Марина Бойко", 30, "Кросфіт",
                         "Групові та індивідуальні тренування у функціональній зоні.", True, 1450, 50.0),
                        (104, "Хатха-Йога та Стретчинг", "Ірина Ткаченко", 30, "Йога та пілатес",
                         "Ранкові та вечірні групові заняття з відновлення гнучкості.", True, 1200, 50.0),
                        (105, "Бокс та Кікбоксинг (8 занять)", "Дмитро Бондаренко", 30, "Бойові мистецтва",
                         "Тренування на рингу в групах до 10 осіб під керівництвом майстра спорту.", True, 1350, 50.0),
                    ]
                    for p_tuple in initial_plans:
                        club.add_plan(MembershipPlan(*p_tuple))

                    club.register_client(
                        Client(1, "Андрій Мельник", "+380671234567", "melnyk@sportclub.ua", birth_date="14.03.1999"))
                    club.register_client(Client(2, "Софія Кравченко", "+380509876543", "kravchenko@sportclub.ua",
                                                birth_date="21.08.2001"))
                    club.register_client(Client(3, "Максим Тимченко", "+380931112233", "tymchenko@sportclub.ua",
                                                birth_date="05.12.1997"))

                    club.issue_subscription(101, 1, simulate_days_ago=5)
                    club.issue_subscription(102, 2, simulate_days_ago=50)  
                else:
                    club.sync_from_db()

                root = tk.Tk()
                app = SportClubApp(root, club)
                root.protocol("WM_DELETE_WINDOW", lambda: [db_module.conn.close(), root.destroy()])
                app.prompt_authentication()
                root.mainloop()