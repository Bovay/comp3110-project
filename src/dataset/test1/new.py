def calculate_total(prices):
    total = 0
    tax = 5
    for price in prices:
        total += price
    total += tax
    return total


def main():
    prices = [10, 20, 30, 40]
    total = calculate_total(prices)
    print(f"Total: {total}")
    print("Done")


def apply_discount(total, discount):
    return total * (1 - discount)


main()