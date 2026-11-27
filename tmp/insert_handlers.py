import sys

main_path = '/home/troll38/Рабочий стол/aiogram_bot/print_bot.py'
handlers_path = '/tmp/ai_handlers.py'

with open(main_path, 'r', encoding='utf-8') as f:
    main_content = f.read()

with open(handlers_path, 'r', encoding='utf-8') as f:
    handlers_content = f.read()

marker = '# ============ ПРОСМОТР ЗАКАЗОВ ============'
if marker not in main_content:
    print('ERROR: Marker not found')
    sys.exit(1)

# Insert handlers before marker
new_content = main_content.replace(marker, handlers_content + '\n' + marker)

with open(main_path, 'w', encoding='utf-8') as f:
    f.write(new_content)

print('Handlers inserted successfully!')
print(f'New file size: {len(new_content)} bytes')
