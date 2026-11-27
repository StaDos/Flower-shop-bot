
        const tg = (window.Telegram && window.Telegram.WebApp) ? window.Telegram.WebApp : null;
        if (tg) { tg.expand(); }
        let cart = {};
        let currentCategory = 'all';
        let allProducts = [];
        let contentData = {};

        // ---------- Статуси товару ----------
        // Кількість (stock) на сайті не показуємо — лише статус.
        const MAX_ITEM_QTY = 20;
        const STATUS_META = {
            in_stock:     { label: 'В наявності',      icon: '✅', buyable: true },
            promo:        { label: 'Акція',            icon: '🔥', buyable: true },
            blooming:     { label: 'Цвіте зараз', icon: '🌸', buyable: true },
            out_of_stock: { label: 'Немає в наявності', icon: '⛔', buyable: false },
            in_progress:  { label: 'Скоро у продажу',  icon: '⏳', buyable: false }
        };

        function statusMeta(status) {
            return STATUS_META[status] || STATUS_META.out_of_stock;
        }

        function isBuyable(product) {
            return !!product && statusMeta(product.status).buyable;
        }

        // HTML-бейдж статусу (використовується в картці та в модалці)
        function statusBadgeHTML(status, extraClass) {
            const meta = statusMeta(status);
            const cls = 'product-status status-' + (STATUS_META[status] ? status : 'out_of_stock');
            return `<span class="${cls}${extraClass ? ' ' + extraClass : ''}">${meta.icon} ${meta.label}</span>`;
        }

        // Текст на місці кнопки «Додати», якщо товар купити не можна
        function disabledButtonLabel(status) {
            return status === 'in_progress' ? 'Скоро у продажу' : 'Немає в наявності';
        }

        // ---------- Меню (бургер) ----------
        window.toggleMenu = function () {
            const menu = document.getElementById('mobileMenu');
            const btn = document.getElementById('burgerBtn');
            const open = menu.classList.toggle('is-open');
            btn.classList.toggle('is-open', open);
            btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        };

        window.closeMenu = function () {
            const menu = document.getElementById('mobileMenu');
            const btn = document.getElementById('burgerBtn');
            menu.classList.remove('is-open');
            btn.classList.remove('is-open');
            btn.setAttribute('aria-expanded', 'false');
        };

        // Пункт мобільного меню: закриваємо меню і відкриваємо відповідну модалку
        window.menuAction = function (key) {
            closeMenu();
            if (key === 'reviews') openReviewsModal();
            else openContentModal(key);
        };

        // Клік поза меню закриває його
        document.addEventListener('click', function (e) {
            const menu = document.getElementById('mobileMenu');
            if (!menu.classList.contains('is-open')) return;
            if (e.target.closest('.site-header')) return;
            closeMenu();
        });

        // ---------- Заглушка для відсутніх фото ----------
        // SVG-іконка рослини у сірому квадраті — замість «битої картинки».
        const PLANT_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" ' +
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
            '<path d="M12 21V11"/><path d="M12 11c0-3.5 2.5-6 6-6 0 3.5-2.5 6-6 6z"/>' +
            '<path d="M12 14c0-2.8-2-4.8-4.8-4.8 0 2.8 2 4.8 4.8 4.8z"/><path d="M7 21h10"/></svg>';

        function placeholderHTML() {
            return '<div class="thumb-placeholder">' + PLANT_SVG + '<span>Фото відсутнє</span></div>';
        }

        // Ставить фото у контейнер; якщо URL порожній або файл не завантажився —
        // показує сіру заглушку (клас is-empty).
        function setImage(wrap, img, url, alt) {
            if (!wrap || !img) return;
            if (!url) {
                wrap.classList.add('is-empty');
                img.removeAttribute('src');
                return;
            }
            wrap.classList.remove('is-empty');
            img.alt = alt || '';
            img.onerror = function () {
                // Файл фізично відсутній або 404 — перемикаємось на заглушку
                wrap.classList.add('is-empty');
                img.onerror = null;
                img.removeAttribute('src');
            };
            img.src = url;
        }

        async function loadContent() {
            const res = await fetch('/api/content');
            contentData = await res.json();
        }


        // ---------- Динамічна модалка "Що цвіте зараз" ----------
        async function openBloomingModal() {
            const res = await fetch('/api/blooming', { headers: { 'ngrok-skip-browser-warning': 'true' } });
            const data = await res.json();
            const modal = document.getElementById('contentModal');
            document.getElementById('contentTitle').textContent = 'Що цвіте зараз';
            let body = '';
            if (!data.items || data.items.length === 0) {
                body = '<p>Наразі немає актуальних записів. Загляньте пізніше!</p>';
            } else {
                body = '<div style="display:grid;gap:14px;">';
                for (const item of data.items) {
                    body += '<div class="bloom-card">';
                    if (item.image_url) {
                        body += '<div class="thumb"><img src="' + item.image_url + '" alt="" loading="lazy" ' +
                            'onerror="this.parentNode.classList.add(\'is-empty\');this.removeAttribute(\'src\');">' +
                            placeholderHTML() + '</div>';
                    } else {
                        body += '<div class="thumb is-empty">' + placeholderHTML() + '</div>';
                    }
                    body += '<h3>' + item.name + '</h3>';
                    if (item.description) {
                        body += '<p>' + item.description + '</p>';
                    }
                    body += '</div>';
                }
                body += '</div>';
            }
            document.getElementById('contentBody').innerHTML = body;
            modal.style.display = 'flex';
        }

        async function loadProducts() {
            const res = await fetch('/api/products', { headers: { 'ngrok-skip-browser-warning': 'true' } });
            const data = await res.json();
            allProducts = data.products;
            renderCategories();
            renderCatalog();
        }

        function renderCatalog() {
        const bloomingSection = document.getElementById('bloomingSection');
        const bloomingCatalog = document.getElementById('bloomingCatalog');
        const catalog = document.getElementById('catalog');
        const countEl = document.getElementById('catalogCount');

        // Очищаємо обидва контейнери
        bloomingCatalog.innerHTML = '';
        catalog.innerHTML = '';

        // Розділяємо товари на дві групи
        const bloomingProducts = allProducts.filter(p => p.status === 'blooming');
        const regularProducts = allProducts.filter(p => p.status !== 'blooming');

        // Фільтруємо звичайні товари за категорією
        const filteredRegular = currentCategory === 'all' 
            ? regularProducts 
            : regularProducts.filter(p => p.category === currentCategory);
        // Сортуємо за статусом
        const STATUS_PRIORITY = {
            'promo': 0,
            'in_stock': 1,
            'in_progress': 2,
            'out_of_stock': 3
        };
        const sortedRegular = [...filteredRegular].sort((a, b) => {
            const aPriority = STATUS_PRIORITY[a.status] ?? 99;
            const bPriority = STATUS_PRIORITY[b.status] ?? 99;
            return aPriority - bPriority;
        });
        // Показуємо/ховаємо секцію "Що цвіте зараз"
        if (bloomingProducts.length > 0) {
            bloomingSection.style.display = 'block';
            bloomingProducts.forEach(p => {
                bloomingCatalog.appendChild(createProductCard(p));
            });
        } else {
            bloomingSection.style.display = 'none';
        }

        // Основний каталог
        if (countEl) countEl.textContent = sortedRegular.length + ' позицій';
            sortedRegular.forEach(p => {
                catalog.appendChild(createProductCard(p));
        });
    }

    function renderCategories() {
        const container = document.getElementById('categories');
        if (!container) return;
    
        // Отримуємо унікальні категорії з товарів
        const categories = [...new Set(allProducts.map(p => p.category).filter(Boolean))];
    
        // Очищаємо, залишаємо тільки "Усі"
        container.innerHTML = '<button class="cat-btn active" data-cat="all">Усі</button>';
    
        // Додаємо категорії
        categories.forEach(cat => {
            const btn = document.createElement('button');
            btn.className = 'cat-btn';
            btn.dataset.cat = cat;
            btn.textContent = cat;
            container.appendChild(btn);
        });
    
        // Обробники кліку
        container.querySelectorAll('.cat-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                container.querySelectorAll('.cat-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                currentCategory = btn.dataset.cat;
                renderCatalog();
            });
        });
    }

    // Допоміжна функція для створення картки (щоб не дублювати код)
    function createProductCard(p) {
        const card = document.createElement('div');
        card.className = 'product-card';
        const safeName = p.name.replace(/'/g, "\\'");
        const buyable = isBuyable(p);
        const actionHTML = buyable
            ? `<button class="add-to-cart-btn" onclick="event.stopPropagation(); addToCart(${p.id}, '${safeName}', ${p.price})">Додати</button>`
            : `<button class="add-to-cart-btn" disabled aria-disabled="true">${disabledButtonLabel(p.status)}</button>`;
        const qtyHTML = buyable
            ? `<div class="quantity-row" onclick="event.stopPropagation()">
                <button class="qty-btn" onclick="changeQty(${p.id}, -1, '${safeName}', ${p.price})">−</button>
                <span class="qty-value" id="qty_${p.id}">${cart[p.id] ? cart[p.id].count : 0}</span>
                <button class="qty-btn${cart[p.id] && cart[p.id].count >= MAX_ITEM_QTY ? ' is-disabled' : ''}"
                    id="plus_${p.id}"
                    aria-disabled="${cart[p.id] && cart[p.id].count >= MAX_ITEM_QTY ? 'true' : 'false'}"
                    onclick="changeQty(${p.id}, 1, '${safeName}', ${p.price})">+</button>
            </div>`
            : '';
        card.innerHTML = `
            <div class="thumb${p.image_url ? '' : ' is-empty'}">
                <img alt="${p.name}" loading="lazy">
                ${placeholderHTML()}
            </div>
            <div class="product-name">${p.name}</div>
            <div class="product-price">${p.price} грн</div>
            <div class="status-qty-row">
                <div class="status-wrap">
                    ${statusBadgeHTML(p.status, '')}
                </div>
                <div class="qty-wrap">
                    ${qtyHTML}
                </div>
            </div>
            ${actionHTML}
        `;
        const thumb = card.querySelector('.thumb');
        const img = card.querySelector('.thumb img');
        setImage(thumb, img, p.image_url, p.name);
        card.onclick = () => openProductModal(p);
        return card;
    }
        function openProductModal(p) {
            const wrap = document.getElementById('modalImgWrap');
            const img = document.getElementById('modalImg');
            setImage(wrap, img, p.image_url, p.name);
            document.getElementById('modalTitle').textContent = p.name;
            document.getElementById('modalCategory').textContent = 'Категорія: ' + (p.category || 'рослини');
            document.getElementById('modalDesc').textContent = p.description;
            document.getElementById('modalPrice').textContent = p.price + ' грн';

            // Статус замість кількості + блокування кнопки для недоступних товарів
            const statusEl = document.getElementById('modalStatus');
            statusEl.className = 'product-status status-' + (STATUS_META[p.status] ? p.status : 'out_of_stock');
            statusEl.innerHTML = statusBadgeHTML(p.status).replace(/^<span[^>]*>|<\/span>$/g, '');
            const btnAdd = document.getElementById('modalBtnAdd');
            if (isBuyable(p)) {
                btnAdd.disabled = false;
                btnAdd.textContent = 'Додати в кошик';
                btnAdd.onclick = () => { addToCart(p.id, p.name, p.price); closeProductModal(); };
            } else {
                btnAdd.disabled = true;
                btnAdd.textContent = disabledButtonLabel(p.status);
                btnAdd.onclick = null;
            }

            // Друге фото
            const container = document.getElementById('secondPhotoContainer');
            const secondImg = document.getElementById('secondPhoto');
            if (p.image_url2 && p.image_url2.trim() !== '') {
                secondImg.src = p.image_url2;
                container.style.display = 'flex';
            } else {
                container.style.display = 'none';
            }

            document.getElementById('productModal').style.display = 'flex';
        }

        function closeProductModal(e) {
            if (!e || e.target.classList.contains('modal-overlay') || e.target.classList.contains('modal-close')) {
                document.getElementById('productModal').style.display = 'none';
            }
        }

        /* ---------- Ліміт 20 шт на позицію ---------- */
        // Текст точно за ТЗ: контакт для замовлень понад ліміт.
        const LIMIT_MESSAGE = "Для замовлення більше 20 шт. зв'яжіться з нами: @Shdow_Key";

        // Чи є в кошику позиція, якої більше ніж 20 шт
        function cartExceedsLimit() {
            return Object.values(cart).some(item => item.count > MAX_ITEM_QTY);
        }

        // Спливаюче повідомлення (у Telegram — нативний alert, у браузері — тост)
        function showLimitToast() {
            if (tg && tg.showAlert) {
                tg.showAlert(LIMIT_MESSAGE);
                return;
            }
            let toast = document.getElementById('limitToast');
            if (!toast) {
                toast = document.createElement('div');
                toast.id = 'limitToast';
                toast.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);' +
                    'background:#1d3f24;color:#fff;padding:14px 18px;border-radius:10px;font-size:14px;' +
                    'font-weight:600;line-height:1.4;max-width:calc(100vw - 32px);z-index:9000;' +
                    'box-shadow:0 8px 28px rgba(0,0,0,.28);text-align:center;';
                document.body.appendChild(toast);
            }
            toast.textContent = LIMIT_MESSAGE;
            toast.style.display = 'block';
            clearTimeout(window.__limitToastTimer);
            window.__limitToastTimer = setTimeout(() => { toast.style.display = 'none'; }, 4000);
        }

        /* ---------- Блок «Ваше замовлення» у модалці оформлення ----------
           Рендериться з поточного стану `cart`. Викликається при відкритті
           модалки та після кожної зміни кількості/видалення, тому сума
           перераховується миттєво, без перезавантаження сторінки. */
        function renderOrderSummary() {
            const itemsEl = document.getElementById('orderSummaryItems');
            const totalEl = document.getElementById('orderSummaryTotal');
            if (!itemsEl || !totalEl) return;

            const ids = Object.keys(cart);
            let total = 0;

            if (ids.length === 0) {
                itemsEl.innerHTML = '<div class="order-summary-empty">Кошик порожній</div>';
                totalEl.textContent = '0 грн';
                return;
            }
                itemsEl.innerHTML = ids.map(id => {
            const item = cart[id];
            const sum = item.count * item.price;
            total += sum;
            const safeName = escapeHtml(item.name);
            const plusDisabled = item.count >= MAX_ITEM_QTY;
            // Знаходимо товар у allProducts, щоб взяти фото
            const product = allProducts.find(p => String(p.id) === String(id));
            const imgUrl = product && product.image_url ? product.image_url : '';
            return `
                <div class="order-item">
                    <div class="order-item-head">
                        <div class="order-item-info">
                            ${imgUrl 
                                ? `<img class="order-item-thumb" src="${imgUrl}" alt="${safeName}" onerror="this.style.display='none'">`
                                : `<div class="order-item-thumb order-item-thumb--empty">🌿</div>`
                            }
                            <span class="order-item-name">${safeName}</span>
                        </div>
                        <span class="order-item-sum">${sum} грн</span>
                    </div>
                    <div class="order-item-controls">
                        <button type="button" class="order-qty-btn"
                            aria-label="Зменшити кількість"
                            onclick="orderQtyChange('${id}', -1)">−</button>
                        <span class="order-qty-value">${item.count} шт.</span>
                        <button type="button" class="order-qty-btn${plusDisabled ? ' is-disabled' : ''}"
                            aria-label="Збільшити кількість"
                            aria-disabled="${plusDisabled ? 'true' : 'false'}"
                            onclick="orderQtyChange('${id}', 1)">+</button>
                        <button type="button" class="order-item-remove"
                            aria-label="Видалити товар"
                            onclick="orderRemoveItem('${id}')">🗑</button>
                    </div>
                </div>
            `;
        }).join('');

            totalEl.textContent = total + ' грн';
        }

        /* Зміна кількості з блоку «Ваше замовлення».
           На ліміті показуємо підказку і нічого не змінюємо. */
        window.orderQtyChange = function (id, delta) {
            const item = cart[id];
            if (!item) return;
            if (delta > 0 && item.count + delta > MAX_ITEM_QTY) {
                showLimitToast();
                return;
            }
            item.count += delta;
            if (item.count <= 0) delete cart[id];
            syncCartUI();
        };

        /* Видалення позиції з кошика (іконка 🗑) */
        window.orderRemoveItem = function (id) {
            delete cart[id];
            syncCartUI();
            // Якщо кошик спорожнів — закриваємо форму, оформляти нічого
            if (Object.keys(cart).length === 0) {
                closeOrderModal();
                openOrdersModal();
            }
        };

        /* Єдина точка оновлення всього, що залежить від кошика:
           лічильники в картках, бейдж у шапці, блок «Ваше замовлення»,
           кнопка «Замовити» та нативна MainButton у Telegram. */
        function syncCartUI() {
            // Лічильники на картках товарів (якщо картка зараз на екрані)
            for (const id in cart) {
                const qtyEl = document.getElementById('qty_' + id);
                if (qtyEl) qtyEl.innerText = cart[id].count;
            }
            // Позиції, які видалили, треба обнулити в картках
            document.querySelectorAll('[id^="qty_"]').forEach(el => {
                const id = el.id.slice(4);
                if (!cart[id]) el.innerText = '0';
            });
            // Кнопка «+» у картці стає неактивною на ліміті 20 шт
            document.querySelectorAll('[id^="plus_"]').forEach(el => {
                const id = el.id.slice(5);
                const atLimit = !!cart[id] && cart[id].count >= MAX_ITEM_QTY;
                el.classList.toggle('is-disabled', atLimit);
                el.setAttribute('aria-disabled', atLimit ? 'true' : 'false');
            });
            renderOrderSummary();
            updateMainButton();
        }

        // Блокує/розблоковує кнопку оформлення залежно від ліміту
        function refreshOrderLimitUI() {
            const over = cartExceedsLimit();
            const btn = document.getElementById('submitOrderBtn');
            const warn = document.getElementById('cartLimitWarning');
            if (btn) {
                btn.disabled = over;
                btn.textContent = over ? 'Зменшіть кількість' : 'Замовити';
            }
            if (warn) {
                warn.textContent = over ? '⚠️ ' + LIMIT_MESSAGE : '';
                warn.classList.toggle('is-visible', over);
            }
            return over;
        }

        window.changeQty = function (id, delta, name, price) {
            if (!cart[id]) cart[id] = { name, price, count: 0 };
            const next = cart[id].count + delta;
            // Додати понад 20 шт однієї позиції не даємо — показуємо підказку
            if (delta > 0 && next > MAX_ITEM_QTY) {
                showLimitToast();
                refreshOrderLimitUI();
                return;
            }
            cart[id].count = Math.max(0, next);
            if (cart[id].count === 0) delete cart[id];
            syncCartUI();
        };

        window.addToCart = function (id, name, price) {
            if (!cart[id]) cart[id] = { name, price, count: 0 };
            if (cart[id].count + 1 > MAX_ITEM_QTY) {
                showLimitToast();
                refreshOrderLimitUI();
                return;
            }
            cart[id].count += 1;
            syncCartUI();
        };

        function updateMainButton() {
            let totalItems = 0, totalPrice = 0;
            for (let id in cart) { totalItems += cart[id].count; totalPrice += cart[id].count * cart[id].price; }

            // Лічильник у шапці працює і в Telegram, і у звичайному браузері
            updateHeaderCartBadge(totalItems);

            // Кнопка «Замовити» блокується, поки кількість не зменшать
            const over = refreshOrderLimitUI();

            if (!tg) return;
            if (totalItems > 0) {
                tg.MainButton.setText(`🛒 Оформити (${totalItems} шт, ${totalPrice} грн)`);
                tg.MainButton.show();
                // Нативна кнопка Telegram теж неактивна при перевищенні ліміту
                if (over) tg.MainButton.disable(); else tg.MainButton.enable();
            } else { tg.MainButton.hide(); }
        }

        /* Лічильник товарів на іконці кошика в шапці */
        function updateHeaderCartBadge(count) {
            const badge = document.getElementById('cartBadge');
            if (!badge) return;
            if (count > 0) {
                badge.textContent = count > 99 ? '99+' : String(count);
                badge.classList.add('is-visible');
            } else {
                badge.textContent = '0';
                badge.classList.remove('is-visible');
            }
        }

        /* Клік по кошику в шапці: відкриваємо оформлення замовлення.
           У Telegram ховаємо нативну MainButton, щоб не було двох кнопок.
           Довгий клік (або клік по порожньому кошику) — історія замовлень. */
        window.openCartFromHeader = function () {
            const totalItems = Object.values(cart).reduce((s, i) => s + i.count, 0);
            if (totalItems === 0) {
                // Порожній кошик: оформляти нічого, показуємо історію замовлень
                openOrdersModal();
                return;
            }
            if (tg) tg.MainButton.hide();
            renderOrderSummary();
            refreshOrderLimitUI();
            document.getElementById('orderModal').style.display = 'flex';
        };

        /* Перехід з кошика в історію замовлень: ховаємо форму, показуємо список */
        window.openOrdersFromCart = function () {
            document.getElementById('orderModal').style.display = 'none';
            openOrdersModal();
        };

        /* Довгий клік по кошику в шапці = «Мої замовлення».
           touchstart/mousedown запускають таймер, будь-яке завершення його гасить. */
        (function bindCartLongPress() {
            const btn = document.getElementById('headerCartBtn');
            if (!btn) return;
            let timer = null;
            let longPressed = false;

            const start = () => {
                longPressed = false;
                clearTimeout(timer);
                timer = setTimeout(() => {
                    longPressed = true;
                    openOrdersModal();
                }, 550);
            };
            const cancel = () => {
                clearTimeout(timer);
                timer = null;
            };

            btn.addEventListener('touchstart', start, { passive: true });
            btn.addEventListener('touchend', cancel);
            btn.addEventListener('touchcancel', cancel);
            btn.addEventListener('mousedown', start);
            btn.addEventListener('mouseup', cancel);
            btn.addEventListener('mouseleave', cancel);
            // Якщо спрацював довгий клік — гасимо звичайний onclick
            btn.addEventListener('click', (e) => {
                if (longPressed) {
                    e.preventDefault();
                    e.stopPropagation();
                    longPressed = false;
                }
            }, true);
        })();

        if (tg) {
            tg.onEvent('mainButtonClicked', () => {
                // При перевищенні ліміту оформлення не відкриваємо
                if (refreshOrderLimitUI()) { showLimitToast(); return; }
                renderOrderSummary();
                document.getElementById('orderModal').style.display = 'flex';
            });
        }

        window.toggleDeliveryFields = function () {
            const type = document.querySelector('input[name="deliveryType"]:checked').value;
            document.getElementById('deliveryAddressBlock').style.display = type === 'delivery' ? 'block' : 'none';
        };


        window.closeOrderModal = () => {
            document.getElementById('orderModal').style.display = 'none';
            // Повертаємо нативну кнопку Telegram, якщо кошик не порожній
            updateMainButton();
        };
        window.clearCart = function () {
            if (Object.keys(cart).length === 0) return;
            if (!confirm('Очистити кошик повністю?')) return;
            cart = {};
            syncCartUI();
            closeOrderModal();
            updateMainButton();
        };
        // Мої замовлення
        window.openOrdersModal = async function () {
            const userId = (tg && tg.initDataUnsafe && tg.initDataUnsafe.user) ? tg.initDataUnsafe.user.id : 0;
            const modal = document.getElementById('ordersModal');
            const list = document.getElementById('ordersList');
            modal.style.display = 'flex';
            list.innerHTML = '<p>⏳ Завантаження...</p>';
            try {
                const res = await fetch('/api/orders/' + userId, { headers: { 'ngrok-skip-browser-warning': 'true' } });
                const data = await res.json();
                if (!data.orders || data.orders.length === 0) {
                    list.innerHTML = '<p>У вас поки немає замовлень 🗒</p>';
                    return;
                }
                let html = '';
                data.orders.forEach(o => {
                    const date = new Date(o.created_at + 'Z').toLocaleString('uk-UA');
                    const statusColor = o.status === 'Нове' ? '#2a5632' : (o.status === 'Виконано' ? '#1f5c37' : '#6b7280');
                    html += `
                        <div style="background:var(--surface-2); border-radius:6px; padding:14px; margin-bottom:12px; border:1px solid var(--line);">
                            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                                <span style="font-weight:700; font-size:14px;">Замовлення #${o.id}</span>
                                <span style="background:${statusColor}; color:white; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600;">${o.status}</span>
                            </div>
                            <div style="font-size:13px; line-height:1.6; white-space:pre-line;">${o.items}</div>
                            <div style="display:flex; justify-content:space-between; margin-top:8px; font-size:13px; color:var(--muted);">
                                <span>${date}</span>
                                <span style="font-weight:700; color:var(--price);">${o.total} грн</span>
                            </div>
                        </div>
                    `;
                });
                list.innerHTML = html;
            } catch (e) {
                list.innerHTML = '<p>😢 Помилка завантаження замовлень. Спробуйте пізніше.</p>';
            }
        };
        window.closeOrdersModal = function (e) {
            if (!e || e.target.classList.contains('modal-overlay') || e.target.classList.contains('modal-close')) {
                document.getElementById('ordersModal').style.display = 'none';
            }
        };

        window.submitOrder = async function () {
            if (refreshOrderLimitUI()) {
                showLimitToast();
                return;
            }
            const name = document.getElementById('customerName').value.trim();
            const phone = document.getElementById('customerPhone').value.trim();
            if (!name || !phone) {
                alert("Заповніть ім'я та телефон");
                return;
            }

            const deliveryType = document.querySelector('input[name="deliveryType"]:checked').value;
            const address = deliveryType === 'delivery'
                ? document.getElementById('deliveryAddress').value.trim()
                : 'Самовивіз';
            const delivery = deliveryType === 'pickup'
                ? 'Самовивіз (Кропивницький)'
                : `Доставка: ${address}`;

            const orderData = {
                user_id: tg ? (tg.initDataUnsafe?.user?.id || 0) : 0,
                username: tg ? (tg.initDataUnsafe?.user?.username || 'web_user') : 'web_user',
                cart,
                total_price: Object.values(cart).reduce((s, i) => s + i.count * i.price, 0),
                delivery,
                customer_name: name,
                customer_phone: phone
            };

            try {
                const res = await fetch('/api/order', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'ngrok-skip-browser-warning': 'true',
                        'X-Telegram-Init-Data': tg ? (tg.initData || '') : ''
                    },
                    body: JSON.stringify(orderData)
                });

                if (res.ok) {
                    alert('🎉 Дякуємо! Ваше замовлення прийнято. Ми зв\'яжемося з вами найближчим часом.');
                    cart = {};
                    syncCartUI();
                    updateMainButton();
                    closeOrderModal();
                    loadProducts();
                } else {
                    const err = await res.json().catch(() => ({}));
                    alert('Помилка: ' + (err.detail || 'Не вдалося оформити замовлення'));
                }
            } catch (e) {
                alert('Помилка з\'єднання. Спробуйте пізніше.');
            }
        };

        // Контентні модалки
        window.openContentModal = function (key) {
            if (!contentData[key]) return;
            document.getElementById('contentTitle').textContent = contentData[key].title || '';
            document.getElementById('contentBody').innerHTML = contentData[key].body || '';
            document.getElementById('contentModal').style.display = 'flex';
        };
        window.closeContentModal = function (e) {
            if (!e || e.target.classList.contains('modal-overlay') || e.target.classList.contains('modal-close')) {
                document.getElementById('contentModal').style.display = 'none';
            }
        };

        // Відгуки
        window.openReviewsModal = async function () {
            document.getElementById('reviewsModal').style.display = 'flex';
            const res = await fetch('/api/reviews');
            const data = await res.json();
            const list = document.getElementById('reviewsList');
            list.innerHTML = data.reviews.length === 0 ? '<p>Поки що немає відгуків. Будьте першим!</p>' :
                data.reviews.map(r => `<p> <b>${r.username}</b>: ${ r.text }</p> <hr>`).join('');
        };
        window.closeReviewsModal = function (e) {
            if (!e || e.target.classList.contains('modal-overlay') || e.target.classList.contains('modal-close')) {
                document.getElementById('reviewsModal').style.display = 'none';
            }
        };
        window.showReviewForm = () => 
            {document.getElementById('reviewForm').style.display = 'block'; };
        window.submitReview = async function () {
            const name = document.getElementById('reviewName').value.trim();
            const text = document.getElementById('reviewText').value.trim();
            if (!name || !text) return alert("Заповніть ім'я та відгук");
            await fetch('/api/submit_review', {
                method: 'POST',
                headers: {'Content-Type': 'application/json', 'X-Telegram-Init-Data': tg ? tg.initData || '' : '' },
                body: JSON.stringify({username: name, text: text })
            });
            alert('Дякуємо! Ваш відгук надіслано на модерацію.');
            document.getElementById('reviewForm').style.display = 'none';
            document.getElementById('reviewName').value = '';                
            document.getElementById('reviewText').value = '';
            openReviewsModal();
        };

        // Чат
        window.toggleChat = () => {
            const w = document.getElementById('chatWindow');
            const isOpen = w.style.display === 'flex';
            w.style.display = isOpen ? 'none' : 'flex';
            // При відкритті одразу ставимо курсор у поле вводу
            if (!isOpen) {
                const input = document.getElementById('chatInput');
                if (input) setTimeout(() => input.focus(), 50);
            }
        };

        // Екранування тексту, щоб відповідь сервера не ламала розмітку
        function escapeHtml(str) {
            return String(str)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        }

        // Індикатор «помічник друкує»
        function showTyping() {
            const div = document.getElementById('chatMessages');
            const el = document.createElement('div');
            el.className = 'chat-typing';
            el.id = 'chatTyping';
            el.innerHTML = '<span></span><span></span><span></span>';
            div.appendChild(el);
            div.scrollTop = div.scrollHeight;
        }

        function hideTyping() {
            const el = document.getElementById('chatTyping');
            if (el) el.remove();
        }

        window.sendMessage = async () => {
            const input = document.getElementById('chatInput');
            const msg = input.value.trim();
            if (!msg) return;
            appendMessage('Ви', msg, 'msg-user');
            input.value = '';
            showTyping();
            try {
                const res = await fetch('/api/chat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ question: msg })
                });
                const data = await res.json();
                hideTyping();
                appendMessage('Помічник', data.answer || 'Не вдалося отримати відповідь.');
            } catch (err) {
                // Мережа впала — кажемо про це чесно, без вигаданих відповідей
                hideTyping();
                appendMessage('Помічник', 'Немає зв’язку з сервером. Спробуйте ще раз.');
            }
        };

        function appendMessage(sender, text, extraClass) {
            const div = document.getElementById('chatMessages');
            const p = document.createElement('p');
            if (extraClass) p.className = extraClass;
            p.innerHTML = `<b>${escapeHtml(sender)}:</b> ${escapeHtml(text)}`;
            div.appendChild(p);
            div.scrollTop = div.scrollHeight;
        }

        // Enter надсилає повідомлення
        document.addEventListener('DOMContentLoaded', () => {
            const input = document.getElementById('chatInput');
            if (input) {
                input.addEventListener('keydown', (e) => {
                    if (e.key === 'Enter') {
                        e.preventDefault();
                        window.sendMessage();
                    }
                });
            }
        });


        async function loadBottomReviews() {
            const container = document.getElementById('bottomReviews');
            if (!container) return;
            try {
                const res = await fetch('/api/reviews');
                const data = await res.json();
                if (!data.reviews || data.reviews.length === 0) {
                    container.innerHTML = '<p style="color: var(--muted); font-size: 13px;">Поки що немає відгуків. Будьте першим!</p>';
                    return;
                }
                const latest = data.reviews.slice(0, 3);
                container.innerHTML = latest.map(r => `
                    <div class="review-card">
                        <div class="review-author">${escapeHtml(r.username)}</div>
                        <div class="review-text">${escapeHtml(r.text)}</div>
                    </div>
                `).join('');
            } catch (e) {
                container.innerHTML = '<p style="color: var(--muted); font-size: 13px;">Не вдалося завантажити відгуки.</p>';
            }
        }

        loadContent();
        loadProducts();
        loadBottomReviews()

        // ===== Підписка на новини =====
        document.addEventListener('DOMContentLoaded', () => {
            const form = document.getElementById('subscribeForm');
            if (!form) return;
            form.addEventListener('submit', async (e) => {
                e.preventDefault();
                const input = document.getElementById('subscribeInput');
                const contact = input.value.trim();
                if (!contact) return;

                try {
                    const res = await fetch('/api/subscribe', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ contact })
                    });
                    if (res.ok) {
                        alert('Дякуємо! Ми зв\'яжемося з вами.');
                        input.value = '';
                    } else {
                        alert('Не вдалося підписатися. Спробуйте пізніше.');
                    }
                } catch (e) {
                    alert('Помилка з\'єднання. Спробуйте пізніше.');
                }
            });
        });


        // ---------- Адмінка ----------
        // Заголовки для запитів, що змінюють дані: підписаний initData Telegram
        // (сервер перевіряє, що user_id входить у список адміністраторів).
        function adminHeaders(extra) {
            const headers = Object.assign({
                'ngrok-skip-browser-warning': 'true',
                'X-Telegram-Init-Data': tg ? (tg.initData || '') : ''
            }, extra || {});
            // Браузер без Telegram: сервер приймає X-User-Id лише тоді,
            // коли initData відсутній (локальна розробка).
            if (!tg || !tg.initData) {
                const uid = (tg && tg.initDataUnsafe && tg.initDataUnsafe.user) ? tg.initDataUnsafe.user.id : '';
                if (uid) headers['X-User-Id'] = String(uid);
            }
            return headers;
        }

        const STATUS_OPTIONS = [
            { value: 'in_stock', label: '✅ В наявності' },
            { value: 'promo', label: '🔥 Акція' },
            { value: 'blooming', label: '🌸 Цвіте зараз' },
            { value: 'out_of_stock', label: '⛔ Немає в наявності' },
            { value: 'in_progress', label: '⏳ Скоро у продажу' }
        ];

        function switchAdminTab(tab) {
            document.querySelectorAll('.admin-tab').forEach(el => {
                el.classList.toggle('is-active', el.dataset.tab === tab);
            });
            document.querySelectorAll('.admin-section').forEach(el => {
                el.classList.toggle('is-active', el.id === 'adminSection-' + tab);
            });
            if (tab === 'products') loadAdminProducts();
            if (tab === 'blooming') loadBloomingList();
            if (tab === 'stats') initStatsDates();
        }

        function openBloomingAdmin() {
            document.getElementById('bloomingAdmin').style.display = 'flex';
            switchAdminTab('products');
        }

        // Список товарів зі швидкою зміною статусу (dropdown)
        async function loadAdminProducts() {
            const container = document.getElementById('adminProductsList');
            container.innerHTML = '<p class="stats-empty">⏳ Завантаження...</p>';
            try {
                const res = await fetch('/api/admin/products', { headers: adminHeaders() });
                if (res.status === 403) {
                    container.innerHTML = '<p class="stats-empty">⛔ Доступ лише для адміністратора.</p>';
                    return;
                }
                const data = await res.json();
                if (!data.products || data.products.length === 0) {
                    container.innerHTML = '<p class="stats-empty">Товарів ще немає.</p>';
                    return;
                }
                container.innerHTML = data.products.map(p => {
                    const options = STATUS_OPTIONS.map(o =>
                        `<option value="${o.value}"${o.value === p.status ? ' selected' : ''}>${o.label}</option>`
                    ).join('');
                    return `<div class="admin-product-row">
                        <span class="p-name" title="${escapeHtml(p.name)}">${escapeHtml(p.name)}</span>
                        <span class="p-price">${p.price} грн</span>
                        <select class="status-select" onchange="changeProductStatus(${p.id}, this)">${options}</select>
                    </div>`;
                }).join('');
            } catch (e) {
                container.innerHTML = '<p class="stats-empty">😢 Не вдалося завантажити товари.</p>';
            }
        }

        // Швидка зміна статусу без заходу в повне редагування
        async function changeProductStatus(productId, selectEl) {
            const newStatus = selectEl.value;
            selectEl.disabled = true;
            try {
                const res = await fetch('/api/admin/products/' + productId + '/status', {
                    method: 'POST',
                    headers: adminHeaders({ 'Content-Type': 'application/json' }),
                    body: JSON.stringify({ status: newStatus })
                });
                if (!res.ok) throw new Error('HTTP ' + res.status);
                // Оновлюємо локальний кеш, щоб вітрина одразу відобразила зміну
                const product = allProducts.find(p => p.id === productId);
                if (product) product.status = newStatus;
                loadProducts();
            } catch (e) {
                alert('Не вдалося змінити статус. Спробуйте ще раз.');
                loadAdminProducts();
            } finally {
                selectEl.disabled = false;
            }
        }

        // ---------- Статистика ----------
        function initStatsDates() {
            const from = document.getElementById('statsFrom');
            const to = document.getElementById('statsTo');
            if (!from.value || !to.value) {
                const today = new Date();
                const monthAgo = new Date(today.getTime() - 30 * 24 * 60 * 60 * 1000);
                const iso = d => d.toISOString().slice(0, 10);
                from.value = iso(monthAgo);
                to.value = iso(today);
            }
            loadStats();
        }

        async function loadStats() {
            const from = document.getElementById('statsFrom').value;
            const to = document.getElementById('statsTo').value;
            const box = document.getElementById('statsResult');
            box.innerHTML = '<p class="stats-empty">⏳ Завантаження...</p>';
            try {
                const url = '/api/admin/stats?date_from=' + encodeURIComponent(from) +
                    '&date_to=' + encodeURIComponent(to);
                const res = await fetch(url, { headers: adminHeaders() });
                if (res.status === 403) {
                    box.innerHTML = '<p class="stats-empty">⛔ Доступ лише для адміністратора.</p>';
                    return;
                }
                const data = await res.json();
                if (!data.rows || data.rows.length === 0) {
                    box.innerHTML = '<p class="stats-empty">За цей період замовлень не було.</p>';
                    return;
                }
                const rows = data.rows.map(r => `<tr>
                    <td>${escapeHtml(r.name)}</td>
                    <td class="num">${r.qty}</td>
                    <td class="num">${r.total} грн</td>
                </tr>`).join('');
                box.innerHTML = `
                    <table class="stats-table">
                        <thead><tr>
                            <th>Назва товару</th>
                            <th class="num">Кількість, шт</th>
                            <th class="num">Загальна сума</th>
                        </tr></thead>
                        <tbody>${rows}</tbody>
                        <tfoot><tr>
                            <td>Разом (замовлень: ${data.orders_count})</td>
                            <td class="num">${data.total_qty}</td>
                            <td class="num">${data.total_sum} грн</td>
                        </tr></tfoot>
                    </table>
                    <p class="stats-empty" style="padding-top:8px;">Період: ${data.date_from} — ${data.date_to}</p>`;
            } catch (e) {
                box.innerHTML = '<p class="stats-empty">😢 Не вдалося завантажити статистику.</p>';
            }
        }
        function closeBloomingAdmin() {
            document.getElementById('bloomingAdmin').style.display = 'none';
        }
        document.getElementById('bloomingAdmin').addEventListener('click', function (e) {
            if (e.target === this) closeBloomingAdmin();
        });

        async function loadBloomingList() {
            const res = await fetch('/api/blooming', { headers: { 'ngrok-skip-browser-warning': 'true' } });
            const data = await res.json();
            const container = document.getElementById('bloomingList');
            if (!data.items || data.items.length === 0) {
                container.innerHTML = '<p style="color:#999;">Поки що немає записів. Додайте перший!</p>';
                return;
            }
            container.innerHTML = data.items.map(item => `
    <div class="item-row">
      ${item.image_url ? `<img src="${item.image_url}" alt="">` : '<div style="width:50px;height:50px;background:#eee;border-radius:8px;"></div>'}
      <div><b>${item.name}</b>${item.description ? '<br><small>'+item.description+'</small>' : ''}</div>
      <button class="del-btn" onclick="deleteBloomingItem(${item.id})">✕</button>
    </div>
  `).join('');
}

async function addBloomingItem() {
  const name = document.getElementById('newBloomingName').value.trim();
  const desc = document.getElementById('newBloomingDesc').value.trim();
  const fileInput = document.getElementById('newBloomingPhoto');
  let imageUrl = '';
  if (!name) { alert('Введіть назву'); return; }

  if (fileInput.files && fileInput.files[0]) {
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    const uploadRes = await fetch('/api/blooming/upload_photo', {
      method: 'POST',
      headers: {'X-Telegram-Init-Data': tg.initData || ''},
      body: formData
    });
    const uploadData = await uploadRes.json();
    if (uploadData.url) imageUrl = uploadData.url;
  }

  await fetch('/api/blooming', {
    method: 'POST',
    headers: {'Content-Type':'application/json', 'X-Telegram-Init-Data': tg.initData || ''},
    body: JSON.stringify({name, description: desc, image_url: imageUrl})
  });

  document.getElementById('newBloomingName').value = '';
  document.getElementById('newBloomingDesc').value = '';
  document.getElementById('newBloomingPhoto').value = '';
  loadBloomingList();
}

async function deleteBloomingItem(id) {
  if (!confirm('Видалити?')) return;
  await fetch('/api/blooming/' + id, { method: 'DELETE', headers: {'X-Telegram-Init-Data': tg.initData || ''} });
  loadBloomingList();
}

// Відкриття адмінки: 5 швидких тапів по заголовку
(function() {
    const title = document.getElementById('shopTitle');
    if (!title) return;
    let tapCount = 0;
    let tapTimer = null;
    title.addEventListener('click', function() {
        tapCount++;
        if (tapCount === 1) {
            tapTimer = setTimeout(function() { tapCount = 0; }, 1500);
        }
        if (tapCount >= 5) {
            clearTimeout(tapTimer);
            tapCount = 0;
            openBloomingAdmin();
        }
    });
})();

// Автовизначення адміністратора: показуємо кнопку ⚙️ лише «своєму» user_id.
// Сервер перевіряє підписаний initData Telegram, тому підробити це неможливо.
(async function detectAdmin() {
    try {
        const res = await fetch('/api/admin/me', { headers: adminHeaders() });
        if (!res.ok) return;
        const data = await res.json();
        if (data.is_admin) {
            const btn = document.getElementById('adminButton');
            if (btn) btn.style.display = 'flex';
        }
    } catch (e) {
        // Не адмін або мережа недоступна — кнопку просто не показуємо
    }
})();
    
