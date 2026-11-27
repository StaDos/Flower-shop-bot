with open('frontend/index.html', 'r', encoding='utf-8') as f:
    html = f.read()

# 1. Replace the onclick for the "Що цвіте" button
html = html.replace(
    "openContentModal('blooming')",
    "openBloomingModal()"
)

# 2. Add the new function openBloomingModal before loadProducts
new_func = '''
// ---------- Динамічна модалка "Що цвіте зараз" ----------
async function openBloomingModal() {
    const res = await fetch('/api/blooming', {headers: {'ngrok-skip-browser-warning':'true'}});
    const data = await res.json();
    const modal = document.getElementById('contentModal');
    document.getElementById('contentTitle').textContent = '\u0429\u043E \u0446\u0432\u0456\u0442\u0435 \u0437\u0430\u0440\u0430\u0437';
    let body = '';
    if (!data.items || data.items.length === 0) {
        body = '<p>\u041D\u0430\u0440\u0430\u0437\u0456 \u043D\u0435\u043C\u0430\u0454 \u0430\u043A\u0442\u0443\u0430\u043B\u044C\u043D\u0438\u0445 \u0437\u0430\u043F\u0438\u0441\u0456\u0432. \u0417\u0430\u0433\u043B\u044F\u043D\u044C\u0442\u0435 \u043F\u0456\u0437\u043D\u0456\u0448\u0435!</p>';
    } else {
        body = '<div style="display:grid;gap:16px;">';
        for (const item of data.items) {
            body += '<div style="background:var(--tg-secondary-bg);border-radius:16px;padding:12px;border:1px solid rgba(0,0,0,0.04);">';
            if (item.image_url) {
                body += '<img src="' + item.image_url + '" alt="" style="width:100%;height:160px;object-fit:cover;border-radius:12px;margin-bottom:8px;">';
            }
            body += '<h3 style="margin:0 0 4px;font-size:16px;">' + item.name + '</h3>';
            if (item.description) {
                body += '<p style="margin:0;font-size:14px;color:#555;line-height:1.4;">' + item.description + '</p>';
            }
            body += '</div>';
        }
        body += '</div>';
    }
    document.getElementById('contentBody').innerHTML = body;
    modal.style.display = 'flex';
}
'''

html = html.replace('async function loadProducts()', new_func + '\nasync function loadProducts()')

with open('frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(html)

print('OK')
