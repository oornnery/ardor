"""The pages of the navigation: title and icon, shared by the bottom bar, the sidebar and the header."""

SCREENS = {
    "home": ("Home", "house"),
    "activity": ("Activity", "receipt-text"),
    "budgets": ("Budgets", "chart-pie"),
    "settings": ("Settings", "settings"),
}
DETAIL = "transaction"  # opened from a list, so it is not in the navigation
