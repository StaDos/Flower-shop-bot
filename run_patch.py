import sys
main = '/home/troll38/Рабочий стол/aiogram_bot/print_bot.py'
handlers = '/home/troll38/Рабочий стол/веб_апп/bots_for_mriya/tmp/ai_handlers.py'
with open(main, 'r', encoding='utf-8') as f:
    m = f.read()
with open(handlers, 'r', encoding='utf-8') as f:
    h = f.read()
marker = '# ============ ПРОСМОТР ЗАКАЗОВ ============'
if marker not in m:
    print('ERROR: marker not found')
    sys.exit(1)
m = m.replace(marker, h + '
' + marker)
with open(main, 'w', encoding='utf-8') as f:
    f.write(m)
print('SUCCESS: handlers inserted')
