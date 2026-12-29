"""Generate deterministic synthetic examples. Run from the project root."""

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd


def generate(directory: Path, seed: int = 42) -> None:
    rng = random.Random(seed)
    first = ["Алексей", "Мария", "Ирина", "Денис", "Ольга", "Павел", "Дарья", "Михаил"]
    last = ["Лесов", "Речная", "Полевой", "Соснова", "Берёзов", "Луговая", "Ветров"]
    cities = ["Казань", "Самара", "Томск", "Пермь", "Тула"]
    statuses = ["active", "inactive", "new"]
    clean = []
    for i in range(700):
        clean.append({"customer_id": f"{i+1:06}", "first_name": rng.choice(first), "last_name": rng.choice(last),
                      "email": f"customer{i+1}@example.com", "phone": f"+1 202 555 {100+i%100:04}",
                      "city": rng.choice(cities),
                      "registration_date": (date(2023, 1, 1) + timedelta(days=rng.randrange(1000))).isoformat(),
                      "age": rng.randrange(18, 76), "total_spent": round(rng.uniform(100, 50000), 2),
                      "customer_status": rng.choice(statuses)})
    messy = [row.copy() for row in clean]
    for i, row in enumerate(messy):
        if i % 5 == 0:
            row["first_name"] = f"  {row['first_name']}  "
            row["city"] = row["city"].upper()
        if i % 7 == 0:
            row["email"] = row["email"].upper()
            row["phone"] = row["phone"].replace(" ", "-")
        if i % 11 == 0:
            row["email"] = ""
        if i % 17 == 0:
            row["email"] = "invalid-address"
        if i % 9 == 0:
            row["registration_date"] = date.fromisoformat(row["registration_date"]).strftime("%d/%m/%Y")
        if i % 13 == 0:
            row["age"] = str(row["age"])
            row["total_spent"] = str(row["total_spent"]).replace(".", ",")
        if i % 29 == 0:
            row["total_spent"] = "нет данных"
            row["customer_status"] = "unknown"
        if i % 41 == 0:
            row["age"] = 250
        if i % 19 == 0:
            row["city"] = ""
        row["unused"] = ""
    messy.extend(row.copy() for row in messy[:45])
    products = []
    for i in range(600):
        products.append({"sku": f"SKU-{i+1:05}", "product_name": f"  {rng.choice(['Лампа', 'Кружка', 'Блокнот'])} {i+1} ",
                         "price": str(round(rng.uniform(100, 9000), 2)).replace(".", ",") if i % 3 else "ошибка",
                         "category": rng.choice(["Дом", "Канцелярия", "", "прочее"])})
    products.extend(row.copy() for row in products[:20])
    directory.mkdir(parents=True, exist_ok=True)
    dirty = pd.DataFrame(messy)
    dirty.to_excel(directory / "messy_customers.xlsx", index=False)
    dirty.to_csv(directory / "messy_customers.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(clean).to_excel(directory / "clean_customers.xlsx", index=False)
    pd.DataFrame(products).to_excel(directory / "messy_products.xlsx", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/demo"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate(args.output, args.seed)
    print(f"Демо-файлы созданы в {args.output}")
