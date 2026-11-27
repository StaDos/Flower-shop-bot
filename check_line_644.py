import shutil

main = '/home/troll38/Рабочий стол/aiogram_bot/print_bot.py'
# copy to /tmp
shutil.copy(main, '/tmp/print_bot_check.py')

with open('/tmp/print_bot_check.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Show lines around 644
for i in range(max(639, 0), min(len(lines), 650)):
    print(f'{i+1}: {lines[i]}', end='')
