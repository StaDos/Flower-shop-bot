# -*- coding: utf-8 -*-
import sys

main_path = '/home/troll38/Рабочий стол/aiogram_bot/print_bot.py'
handlers_path = '/home/troll38/Рабочий стол/веб_апп/bots_for_mriya/tmp/ai_handlers.py'

try:
    with open(main_path, 'r', encoding='utf-8') as f:
        main_content = f.read()
except FileNotFoundError:
    print(f'ERROR: main file not found at {main_path}')
    sys.exit(1)

try:
    with open(handlers_path, 'r', encoding='utf-8') as f:
        handlers = f.read()
except FileNotFoundError:
    print(f'ERROR: handlers file not found at {handlers_path}')
    sys.exit(1)

marker = '# ============ ПРОСМОТР ЗАКАЗОВ ============'
if marker not in main_content:
    print('ERROR: marker not found in main file')
    sys.exit(1)

new_content = main_content.replace(marker, handlers + '
' + marker)

with open(main_path, 'w', encoding='utf-8') as f:
    f.write(new_content)

print('SUCCESS: Handlers inserted.')
print(f'Old size: {len(main_content)} bytes, New size: {len(new_content)} bytes')
