import random

n = int(input("Numero stimoli: "))
nums = list(range(1, n + 1))
random.shuffle(nums)
print(";".join(str(x) for x in nums))