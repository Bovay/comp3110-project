def calculate_total(prices):
    total = 0
    for price in prices:
        total += price
    return total


def apply_discount(total, discount):
    return total - discount


def main():
    prices = [10, 20, 30]
    total = calculate_total(prices)
    print(total)
    print("Done")


main()