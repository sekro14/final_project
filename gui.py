import csv
import os
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

import requests
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Dark theme palette
BG_MAIN = "#0f172a"
BG_CARD = "#1e293b"
BG_SURFACE = "#162032"
BG_ROW_ALT = "#182338"
BG_HOT = "#3b1f16"
BG_COLD = "#132c3d"
FG_PRIMARY = "#f8fafc"
FG_MUTED = "#94a3b8"
ACCENT_BLUE = "#38bdf8"
ACCENT_ORANGE = "#fb923c"
ACCENT_CYAN = "#22d3ee"
ACCENT_GREEN = "#4ade80"
ACCENT_RED = "#f87171"
BORDER_COLOR = "#334155"


def load_cities(filepath):
    cities = []
    with open(filepath, "r", encoding="utf-8") as file:
        for line in file:
            city = line.strip()
            if city:
                cities.append(city)
    return cities


def get_weather(city, api_key):
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city, "appid": api_key, "units": "metric"}
    try:
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 401:
            return None, "Error (401): Invalid API-Key!"
        if response.status_code == 404:
            return None, f"Error (404): City '{city}' not found."
        if response.status_code == 429:
            return None, "Error (429): API Rate Limit reached. Please wait."
        response.raise_for_status()
        return response.json(), None
    except requests.ConnectionError:
        return None, f"Network error: can't reach API for '{city}'."
    except requests.RequestException as exc:
        return None, f"Error for '{city}': {exc}"


def parse_weather(data):
    return {
        "city": data["name"],
        "country": data["sys"]["country"],
        "temp": data["main"]["temp"],
        "feels_like": data["main"]["feels_like"],
        "temp_min": data["main"]["temp_min"],
        "temp_max": data["main"]["temp_max"],
        "description": data["weather"][0]["description"],
        "humidity": data["main"]["humidity"],
        "wind_speed": data["wind"]["speed"],
        "timestamp": datetime.fromtimestamp(data["dt"]).strftime("%Y-%m-%d %H:%M"),
    }


def export_to_csv(weather_list, filepath):
    report_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    fieldnames = [
        "report_generated",
        "city",
        "country",
        "temp",
        "feels_like",
        "temp_min",
        "temp_max",
        "description",
        "humidity",
        "wind_speed",
        "timestamp",
    ]
    with open(filepath, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for w in weather_list:
            row = dict(w)
            row["report_generated"] = report_time
            writer.writerow(row)


class WeatherGUI:
    COLUMNS = [
        ("city", "City", 145, "w"),
        ("country", "Cntry", 55, "center"),
        ("temp", "Temp", 78, "e"),
        ("feels_like", "Feels", 78, "e"),
        ("temp_min", "Min", 75, "e"),
        ("temp_max", "Max", 75, "e"),
        ("humidity", "Hum%", 65, "e"),
        ("wind_speed", "Wind", 68, "e"),
        ("description", "Description", 175, "w"),
        ("timestamp", "Timestamp", 135, "center"),
        ("note", "Note", 115, "center"),
    ]

    def __init__(self, root):
        self.root = root
        self.root.title("Weather Comparison")
        self.root.geometry("1150x680")
        self.root.minsize(920, 520)
        self.root.configure(bg=BG_MAIN)

        self.api_key = os.getenv("API_KEY")
        self.cities_file = os.path.join(BASE_DIR, "cities_2.txt")
        self.weather_data = []
        self.errors = []
        self.sort_col = "temp"
        self.sort_reverse = True
        self.is_loading = False

        self._configure_styles()
        self._build_ui()

        if not self.api_key:
            self.set_status("Missing API_KEY in .env file!", ACCENT_RED)
        else:
            self.root.after(150, self.refresh_all)

    def _configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(
            "Weather.Treeview",
            background=BG_SURFACE,
            foreground=FG_PRIMARY,
            fieldbackground=BG_SURFACE,
            borderwidth=0,
            rowheight=32,
            font=("Segoe UI", 10),
        )
        style.map(
            "Weather.Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "#ffffff")],
        )
        style.configure(
            "Weather.Treeview.Heading",
            background=BG_CARD,
            foreground=ACCENT_BLUE,
            borderwidth=0,
            relief="flat",
            padding=(8, 10),
            font=("Segoe UI Semibold", 10),
        )
        style.map(
            "Weather.Treeview.Heading",
            background=[("active", "#26354d")],
        )
        style.configure(
            "Vertical.TScrollbar",
            background=BG_CARD,
            troughcolor=BG_MAIN,
            borderwidth=0,
            arrowcolor=FG_MUTED,
        )
        style.configure(
            "Weather.Horizontal.TProgressbar",
            troughcolor=BG_CARD,
            background=ACCENT_BLUE,
            borderwidth=0,
            thickness=6,
        )

    def _build_ui(self):
        # Top header
        header = tk.Frame(self.root, bg=BG_MAIN, padx=20, pady=16)
        header.pack(fill="x")

        title_box = tk.Frame(header, bg=BG_MAIN)
        title_box.pack(side="left")

        tk.Label(
            title_box,
            text="Weather Comparison",
            bg=BG_MAIN,
            fg=FG_PRIMARY,
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        self.file_label = tk.Label(
            title_box,
            text=f"Source: {os.path.basename(self.cities_file)}",
            bg=BG_MAIN,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
        )
        self.file_label.pack(anchor="w")

        btn_box = tk.Frame(header, bg=BG_MAIN)
        btn_box.pack(side="right", pady=4)

        self.btn_choose_file = self._make_button(
            btn_box, "Choose City File", self.choose_file, bg=BG_CARD, fg=FG_PRIMARY
        )
        self.btn_choose_file.pack(side="left", padx=(0, 8))

        self.btn_export = self._make_button(
            btn_box, "Export CSV", self.export_csv_dialog, bg=BG_CARD, fg=ACCENT_GREEN
        )
        self.btn_export.pack(side="left", padx=(0, 8))

        self.btn_refresh = self._make_button(
            btn_box, "Load / Refresh", self.refresh_all, bg="#0284c7", fg="#ffffff"
        )
        self.btn_refresh.pack(side="left")

        # KPI Cards
        cards_frame = tk.Frame(self.root, bg=BG_MAIN, padx=20)
        cards_frame.pack(fill="x", pady=(0, 14))
        cards_frame.columnconfigure((0, 1, 2), weight=1, uniform="cards")

        self.hot_value = self._make_card(cards_frame, 0, "HOTTEST CITY", ACCENT_ORANGE)
        self.cold_value = self._make_card(cards_frame, 1, "COLDEST CITY", ACCENT_CYAN)
        self.count_value = self._make_card(cards_frame, 2, "CITIES LOADED", ACCENT_GREEN)

        # Quick add bar
        add_bar = tk.Frame(self.root, bg=BG_MAIN, padx=20)
        add_bar.pack(fill="x", pady=(0, 10))

        tk.Label(
            add_bar,
            text="Quick lookup:",
            bg=BG_MAIN,
            fg=FG_MUTED,
            font=("Segoe UI", 10),
        ).pack(side="left", padx=(0, 8))

        self.city_entry = tk.Entry(
            add_bar,
            bg=BG_CARD,
            fg=FG_PRIMARY,
            insertbackground=FG_PRIMARY,
            relief="flat",
            font=("Segoe UI", 10),
            width=28,
            highlightthickness=1,
            highlightbackground=BORDER_COLOR,
            highlightcolor=ACCENT_BLUE,
        )
        self.city_entry.pack(side="left", ipady=5, padx=(0, 8))
        self.city_entry.bind("<Return>", lambda _e: self.add_single_city())

        self.btn_add_city = self._make_button(
            add_bar, "Add City", self.add_single_city, bg=BG_CARD, fg=ACCENT_BLUE
        )
        self.btn_add_city.pack(side="left")

        tk.Label(
            add_bar,
            text="Tip: Click any column header to sort",
            bg=BG_MAIN,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
        ).pack(side="right")

        # Progress bar
        self.progress = ttk.Progressbar(
            self.root,
            style="Weather.Horizontal.TProgressbar",
            mode="determinate",
        )
        self.progress.pack(fill="x", padx=20, pady=(0, 8))

        # Single Weather Table
        table_container = tk.Frame(
            self.root,
            bg=BORDER_COLOR,
            padx=1,
            pady=1,
        )
        table_container.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        inner_table = tk.Frame(table_container, bg=BG_SURFACE)
        inner_table.pack(fill="both", expand=True)

        col_ids = [c[0] for c in self.COLUMNS]
        self.tree = ttk.Treeview(
            inner_table,
            columns=col_ids,
            show="headings",
            style="Weather.Treeview",
            selectmode="browse",
        )

        for col_id, heading, width, anchor in self.COLUMNS:
            self.tree.heading(
                col_id,
                text=heading,
                anchor=anchor,
                command=lambda c=col_id: self.sort_by(c),
            )
            self.tree.column(col_id, width=width, minwidth=50, anchor=anchor)

        self.tree.tag_configure("even", background=BG_SURFACE, foreground=FG_PRIMARY)
        self.tree.tag_configure("odd", background=BG_ROW_ALT, foreground=FG_PRIMARY)
        self.tree.tag_configure("hot", background=BG_HOT, foreground=ACCENT_ORANGE)
        self.tree.tag_configure("cold", background=BG_COLD, foreground=ACCENT_CYAN)

        scrollbar = ttk.Scrollbar(
            inner_table, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Footer status bar
        footer = tk.Frame(self.root, bg=BG_CARD, padx=20, pady=8)
        footer.pack(fill="x", side="bottom")

        self.status_label = tk.Label(
            footer,
            text="Ready",
            bg=BG_CARD,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
        )
        self.status_label.pack(side="left")

        self.btn_errors = tk.Button(
            footer,
            text="",
            command=self.show_errors,
            bg=BG_CARD,
            fg=ACCENT_RED,
            activebackground=BG_CARD,
            activeforeground="#fca5a5",
            relief="flat",
            bd=0,
            cursor="hand2",
            font=("Segoe UI Semibold", 9),
        )
        self.btn_errors.pack(side="right")

    def _make_button(self, parent, text, command, bg, fg):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground="#334155",
            activeforeground=fg,
            relief="flat",
            bd=0,
            padx=14,
            pady=6,
            cursor="hand2",
            font=("Segoe UI Semibold", 9),
        )

    def _make_card(self, parent, col, label_text, accent):
        pad_left = 0 if col == 0 else 6
        pad_right = 0 if col == 2 else 6
        card = tk.Frame(
            parent,
            bg=BG_CARD,
            padx=16,
            pady=12,
            highlightthickness=1,
            highlightbackground=BORDER_COLOR,
        )
        card.grid(row=0, column=col, sticky="ew", padx=(pad_left, pad_right))

        tk.Label(
            card,
            text=label_text,
            bg=BG_CARD,
            fg=FG_MUTED,
            font=("Segoe UI Semibold", 8),
        ).pack(anchor="w")

        value_lbl = tk.Label(
            card,
            text="—",
            bg=BG_CARD,
            fg=accent,
            font=("Segoe UI", 13, "bold"),
        )
        value_lbl.pack(anchor="w", pady=(4, 0))
        return value_lbl

    def set_status(self, text, color=FG_MUTED):
        self.status_label.config(text=text, fg=color)

    def _set_controls_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        self.btn_refresh.config(state=state)
        self.btn_choose_file.config(state=state)
        self.btn_add_city.config(state=state)
        self.btn_export.config(state=state)

    def choose_file(self):
        filepath = filedialog.askopenfilename(
            initialdir=BASE_DIR,
            title="Select city list",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if filepath:
            self.cities_file = filepath
            self.file_label.config(text=f"Source: {os.path.basename(filepath)}")
            self.refresh_all()

    def refresh_all(self):
        if self.is_loading:
            return
        if not self.api_key:
            messagebox.showerror("Missing API Key", "API_KEY was not found in .env.")
            return

        try:
            cities = load_cities(self.cities_file)
        except OSError as exc:
            messagebox.showerror("File Error", f"Could not read file:\n{exc}")
            return

        if not cities:
            messagebox.showwarning("Empty File", "No cities found in the selected file.")
            return

        self.is_loading = True
        self._set_controls_enabled(False)
        self.weather_data = []
        self.errors = []
        self.btn_errors.config(text="")
        self.progress.config(maximum=len(cities), value=0)
        self.set_status(f"Loading {len(cities)} cities...", ACCENT_BLUE)

        thread = threading.Thread(target=self._fetch_worker, args=(cities,), daemon=True)
        thread.start()

    def _fetch_worker(self, cities):
        results = []
        errors = []
        total = len(cities)

        for idx, city in enumerate(cities, start=1):
            self.root.after(
                0,
                lambda i=idx, c=city: self._update_progress(i, total, c),
            )
            raw, err = get_weather(city, self.api_key)
            if err:
                errors.append(err)
            elif raw is not None:
                results.append(parse_weather(raw))

        self.root.after(0, lambda: self._on_fetch_done(results, errors))

    def _update_progress(self, current, total, city):
        self.progress.config(value=current)
        self.set_status(f"Fetching ({current}/{total}): {city}...", ACCENT_BLUE)

    def _on_fetch_done(self, results, errors):
        self.weather_data = results
        self.errors = errors
        self.is_loading = False
        self._set_controls_enabled(True)
        self.render_table()

        timestamp = datetime.now().strftime("%H:%M:%S")
        self.set_status(
            f"Updated at {timestamp} — {len(results)} cities loaded.", ACCENT_GREEN
        )
        if errors:
            self.btn_errors.config(
                text=f"{len(errors)} warning(s) — click to view"
            )
        else:
            self.btn_errors.config(text="")

    def add_single_city(self):
        city = self.city_entry.get().strip()
        if not city or self.is_loading:
            return
        if not self.api_key:
            messagebox.showerror("Missing API Key", "API_KEY was not found in .env.")
            return

        self.is_loading = True
        self._set_controls_enabled(False)
        self.set_status(f"Looking up '{city}'...", ACCENT_BLUE)

        def worker():
            raw, err = get_weather(city, self.api_key)
            self.root.after(0, lambda: self._on_single_city_done(city, raw, err))

        threading.Thread(target=worker, daemon=True).start()

    def _on_single_city_done(self, city, raw, err):
        self.is_loading = False
        self._set_controls_enabled(True)

        if err:
            self.set_status(err, ACCENT_RED)
            return

        parsed = parse_weather(raw)
        # Replace if city already in table, otherwise append
        self.weather_data = [
            w for w in self.weather_data if w["city"].lower() != parsed["city"].lower()
        ]
        self.weather_data.append(parsed)
        self.city_entry.delete(0, "end")
        self.render_table()
        self.set_status(
            f"Added {parsed['city']} ({parsed['temp']:.1f} °C).", ACCENT_GREEN
        )

    def sort_by(self, col_id):
        if col_id == "note":
            return
        if self.sort_col == col_id:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = col_id
            self.sort_reverse = col_id in (
                "temp",
                "feels_like",
                "temp_min",
                "temp_max",
                "humidity",
                "wind_speed",
            )
        self.render_table()

    def render_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        if not self.weather_data:
            self.hot_value.config(text="—")
            self.cold_value.config(text="—")
            self.count_value.config(text="0")
            return

        by_temp = sorted(self.weather_data, key=lambda w: w["temp"], reverse=True)
        hottest = by_temp[0]
        coldest = by_temp[-1]

        self.hot_value.config(text=f"{hottest['city']} ({hottest['temp']:.1f} °C)")
        self.cold_value.config(text=f"{coldest['city']} ({coldest['temp']:.1f} °C)")
        err_suffix = f"  ({len(self.errors)} skipped)" if self.errors else ""
        self.count_value.config(text=f"{len(self.weather_data)}{err_suffix}")

        display_list = sorted(
            self.weather_data,
            key=lambda w: w[self.sort_col].lower()
            if isinstance(w[self.sort_col], str)
            else w[self.sort_col],
            reverse=self.sort_reverse,
        )

        # Update sort arrow indicator on headers
        for col_id, heading, _w, _a in self.COLUMNS:
            arrow = ""
            if col_id == self.sort_col:
                arrow = " ▼" if self.sort_reverse else " ▲"
            self.tree.heading(col_id, text=f"{heading}{arrow}")

        for idx, w in enumerate(display_list):
            note = ""
            tag = "even" if idx % 2 == 0 else "odd"
            if w["temp"] == hottest["temp"]:
                note = "HOTTEST"
                tag = "hot"
            elif w["temp"] == coldest["temp"]:
                note = "COLDEST"
                tag = "cold"

            self.tree.insert(
                "",
                "end",
                values=(
                    w["city"],
                    w["country"],
                    f"{w['temp']:.1f} °C",
                    f"{w['feels_like']:.1f} °C",
                    f"{w['temp_min']:.1f} °C",
                    f"{w['temp_max']:.1f} °C",
                    f"{w['humidity']}%",
                    f"{w['wind_speed']:.1f}",
                    w["description"],
                    w["timestamp"],
                    note,
                ),
                tags=(tag,),
            )

    def export_csv_dialog(self):
        if not self.weather_data:
            messagebox.showinfo("No Data", "No weather data to export yet.")
            return

        filepath = filedialog.asksaveasfilename(
            initialdir=BASE_DIR,
            initialfile="weather_report.csv",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not filepath:
            return

        try:
            export_to_csv(self.weather_data, filepath)
            self.set_status(
                f"CSV saved to '{os.path.basename(filepath)}'.", ACCENT_GREEN
            )
        except OSError as exc:
            messagebox.showerror("Export Error", f"Could not save CSV:\n{exc}")

    def show_errors(self):
        if not self.errors:
            return
        messagebox.showwarning(
            "Skipped Cities / Warnings",
            "\n".join(self.errors),
        )


def main():
    root = tk.Tk()
    WeatherGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
