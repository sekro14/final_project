import os
from dotenv import load_dotenv
import requests
from datetime import datetime
import csv

from rich.console import Console
from rich.table import Table

console = Console()
 
load_dotenv()
api_key = os.getenv("API_KEY")


#print(data)

def load_cities(filename="cities_2.txt"):
    cities = []
    try:
        with open(filename, "r", encoding="utf-8") as file:
            for line in file:
                city = line.strip()
                if city:
                    cities.append(city)
    except FileNotFoundError:
        print(f"Error: This file '{filename}' was not found.")
        return []
    except OSError as e:
        print(f"Error while reading this file '{filename}': {e}")
        return []
    return cities


#print(staedte)

# def get_weather(city, api_key):
#     url = "http://api.openweathermap.org/data/2.5/weather"
#     params = {"q": city, "appid": api_key, "units": "metric"}
#     response = requests.get(url, params=params, timeout=10)
#     data = response.json()
#     return data

def get_weather(city, api_key):
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city, "appid": api_key, "units": "metric"}
    try:
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 401:
            print("Error (401): Invalid API-Key!")
            return None
        if response.status_code == 404:
            print(f"Error (404): City '{city}' not found.")
            return None
        if response.status_code == 429:
            print("Error (429): API Rate Limit reached. Please wait.")
            return None
        response.raise_for_status()
        return response.json()
    except requests.ConnectionError:
        print(f"Networkerror: cant find this city '{city}'.")
        return None
    except requests.RequestException as e:
        print(f"Error at this city: '{city}': {e}")
        return None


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

def display_table(weather_list):
    if not weather_list:
        print("Can't display any weather data")
        return
    # sorted by temperature (reverse=True, warmest on top)
    sorted_list = sorted(weather_list, key=lambda w: w["temp"], reverse=True)
    hottest = sorted_list[0]    # first hottest
    coldest = sorted_list[-1]   # last coldest

    header = (
        f"{'City':<15} {'Cntry':<5} {'Temp':>7} {'Feels':>7} {'Min':>7} {'Max':>7} "
        f"{'Hum%':>5} {'Wind':>5}  {'Description':<20} {'Timestamp':<16} {'Note'}"
    )
    print("\n" + header)
    print("-" * len(header))

    for w in sorted_list:
        note = ""
        if w["temp"] == hottest["temp"]:
            note = "<-- HOTTEST"
        elif w["temp"] == coldest["temp"]:
            note = "<-- COLDEST"

        print(
            f"{w['city']:<15} {w['country']:<5} {w['temp']:>6.1f}C {w['feels_like']:>6.1f}C "
            f"{w['temp_min']:>6.1f}C {w['temp_max']:>6.1f}C {w['humidity']:>4}% "
            f"{w['wind_speed']:>5.1f}  {w['description']:<20} {w['timestamp']:<16} {note}"
        )

    print("-" * len(header))
    print(f"Hottest city: {hottest['city']} ({hottest['temp']:.1f}C)")
    print(f"Coldest city: {coldest['city']} ({coldest['temp']:.1f}C)\n")

table = Table(title="Weather Comparison")

def display_rich_table(weather_list):
    if not weather_list:
        print("Can't display any weather data")
        return
    # sorted by temperature (reverse=True, warmest on top)
    sorted_list = sorted(weather_list, key=lambda w: w["temp"], reverse=True)
    hottest = sorted_list[0]    # first hottest
    coldest = sorted_list[-1]   # last coldest

    table.add_column("City", style="cyan")
    table.add_column("Cntry", style="green")
    table.add_column("Temp", style="magenta", justify="right")
    table.add_column("Feels", style="yellow", justify="right")
    table.add_column("Min", style="cyan", justify="right")
    table.add_column("Max", style="dark_orange", justify="right")
    table.add_column("Hum%", style="green")
    table.add_column("Wind", style="grey70")
    table.add_column("Description", style="purple")
    table.add_column("Timestamp", style="cyan")
    table.add_column("Note", style="red")
    for w in sorted_list:
        note = ""
        if w["temp"] == hottest["temp"]:
            note = "<-- HOTTEST"
        elif w["temp"] == coldest["temp"]:
            note = "<-- COLDEST"
        table.add_row(
            w['city'],
            w['country'], 
            f"{w['temp']:.1f}C",
            f"{w['feels_like']:.1f}C",
            f"{w['temp_min']:.1f}C",
            f"{w['temp_max']:.1f}C",
            f"{w['humidity']}%",
            f"{w['wind_speed']:.1f}", 
            w['description'], 
            w['timestamp'],
            note
            )

    console.print(table)



def export_to_csv(weather_list, filename="weather_report.csv"):
    if not weather_list:
        print("Keine Daten für den CSV-Export vorhanden.")
        return

    report_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    fieldnames = [
        "report_generated", "city", "country", "temp", "feels_like",
        "temp_min", "temp_max", "description", "humidity", "wind_speed", "timestamp"
    ]

    try:
        with open(filename, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            for w in weather_list:
                row = dict(w)
                row["report_generated"] = report_time
                writer.writerow(row)
        print(f"CSV-Report gespeichert als '{filename}'.")
    except OSError as e:
        print(f"Fehler beim Speichern der CSV-Datei: {e}")


staedte = load_cities()
all_weather = []

for stadt in staedte:
    raw = get_weather(stadt, api_key)
    if raw is not None:
        parsed = parse_weather(raw)
        all_weather.append(parsed)



export_to_csv(all_weather)

display_table(all_weather)

display_rich_table(all_weather)




