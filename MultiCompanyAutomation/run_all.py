from automation import connect_gmail, run_company


COMPANIES = [
    {
        "name": "Amazon",
        "homepage": "https://www.amazon.in/",
        "search_url": "https://www.amazon.in/s?k={query}",
        "otp_sender": None,
        "otp_subject": None,
        "otp_regex": None,
        "otp_selector": None,
        "submit_selector": None,
        "search_items": [
            "laptops", "mobiles", "headphones", "smart watches",
            "keyboards", "gaming mouse", "monitors", "tablets",
            "cameras", "bluetooth speakers"
        ],
    },
    {
        "name": "Flipkart",
        "homepage": "https://www.flipkart.com/",
        "search_url": "https://www.flipkart.com/search?q={query}",
        "otp_sender": None,
        "otp_subject": None,
        "otp_regex": None,
        "otp_selector": None,
        "submit_selector": None,
        "search_items": [
            "laptops", "mobiles", "headphones", "smart watches",
            "keyboards", "gaming mouse", "monitors", "tablets",
            "cameras", "bluetooth speakers"
        ],
    },
    {
        "name": "Myntra",
        "homepage": "https://www.myntra.com/",
        "search_url": "https://www.myntra.com/{query}",
        "otp_sender": None,
        "otp_subject": None,
        "otp_regex": None,
        "otp_selector": None,
        "submit_selector": None,
        "search_items": [
            "men-shirts", "women-kurtas", "jeans", "shoes",
            "sneakers", "jackets", "watches", "handbags",
            "tshirts", "sunglasses"
        ],
    },
    {
        "name": "Meesho",
        "homepage": "https://www.meesho.com/",
        "search_url": "https://www.meesho.com/search?q={query}",
        "otp_sender": None,
        "otp_subject": None,
        "otp_regex": None,
        "otp_selector": None,
        "submit_selector": None,
        "search_items": [
            "shirts", "shoes", "watches", "sarees", "kurtis",
            "handbags", "toys", "kitchen-items", "mobile-covers",
            "home-decor"
        ],
    },
    {
        "name": "AJIO",
        "homepage": "https://www.ajio.com/",
        "search_url": "https://www.ajio.com/search/?text={query}",
        "otp_sender": None,
        "otp_subject": None,
        "otp_regex": None,
        "otp_selector": None,
        "submit_selector": None,
        "search_items": [
            "shirts", "dresses", "jeans", "shoes", "sneakers",
            "jackets", "watches", "handbags", "tshirts", "sunglasses"
        ],
    },
]


def main():
    print("Connecting to Gmail...")
    gmail_service = connect_gmail()
    print("Gmail API connection successful.")

    for company in COMPANIES:
        run_company(company, gmail_service)

    print("\nAll configured company runs have finished.")


if __name__ == "__main__":
    main()
