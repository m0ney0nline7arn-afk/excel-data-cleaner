"""Editable starting points for common business tables."""


def rule(op, columns=None, **options):
    return {"op": op, "columns": columns or [], **options}


PRESETS = {
    "Клиентская база": {
        "schema": ["customer_id", "first_name", "last_name", "email", "phone"],
        "rules": [
            rule("text", ["first_name", "last_name", "email", "phone"], action="spaces"),
            rule("text", ["email"], action="lower"),
            rule("phone", ["phone"]),
            rule("check", ["email"], kind="email"),
            rule("check", ["phone"], kind="phone"),
            rule("drop_duplicates", ["customer_id"], keep="first"),
        ],
    },
    "Каталог товаров": {
        "schema": ["sku", "product_name", "price", "category"],
        "rules": [
            rule("text", ["sku", "product_name", "category"], action="spaces"),
            rule("number", ["price"], decimal=".", thousands=""),
            rule("check", ["sku", "product_name", "category"], kind="required"),
            rule("check", ["price"], kind="nonnegative"),
            rule("drop_duplicates", ["sku"], keep="first"),
        ],
    },
    "Заказы": {
        "schema": ["order_id", "order_date", "total"],
        "rules": [
            rule("date", ["order_date"], order="reject", format="iso"),
            rule("number", ["total"], decimal=".", thousands=""),
            rule("check", ["order_id", "order_date", "total"], kind="required"),
            rule("drop_duplicates", ["order_id"], keep="first"),
        ],
    },
    "Контакты": {
        "schema": ["name", "email", "phone"],
        "rules": [
            rule("text", ["name", "email", "phone"], action="spaces"),
            rule("text", ["email"], action="lower"),
            rule("phone", ["phone"]),
            rule("check", ["email"], kind="email"),
            rule("check", ["phone"], kind="phone"),
            rule("drop_duplicates", ["name", "email", "phone"], keep="first"),
        ],
    },
}
