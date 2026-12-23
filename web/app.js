/* Python이 생성한 예제 결과를 표시한다. 계산은 parcelsplit.model에서 수행한다. */
const $ = id => document.getElementById(id);
const names = { nearest: '빠른 도착 우선', greedy: '증분 비용 탐욕', optimal: '정확 최적화' };
const descriptions = {
  nearest: '도착이 빠른 창고부터 배정',
  greedy: '상품마다 추가 비용이 작은 창고 선택',
  optimal: '창고 조합의 총비용 최소화'
};
const profiles = {
  balanced: '여러 창고에 일반적인 수준으로 재고가 분포합니다.',
  fragmented: '상품별 재고가 여러 창고에 흩어진 조건입니다.',
  urgent: '기본 약속 배송일이 2일인 주문입니다.'
};
const won = n => n.toLocaleString('ko-KR') + '원';
let selected = 'optimal';
let current;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function availableSeeds(profile) {
  return [...new Set(Object.keys(window.PARCELSPLIT_DEMOS)
    .filter(key => key.startsWith(profile + ':')).map(key => Number(key.split(':')[1])))].sort((a, b) => a - b);
}

function setSeeds(preferred = 44) {
  const seeds = availableSeeds($('profile').value);
  $('seed').replaceChildren(...seeds.map(seed => {
    const option = element('option', '', '표본 ' + seed);
    option.value = seed;
    return option;
  }));
  if (seeds.includes(Number(preferred))) $('seed').value = preferred;
}

function renderPlans() {
  const max = Math.max(...current.plans.map(plan => plan.total_cost), 1);
  $('plans').replaceChildren(...current.plans.map(plan => {
    const card = element('button', 'plan-card' + (selected === plan.method ? ' selected' : ''));
    card.type = 'button';
    card.setAttribute('aria-pressed', String(selected === plan.method));
    const title = element('span', 'plan-title', names[plan.method]);
    if (plan.method === 'optimal') title.append(element('span', 'best', '최소 비용'));
    card.append(title, element('span', 'plan-description', descriptions[plan.method]),
      element('strong', 'plan-cost', won(plan.total_cost)),
      element('span', 'plan-meta', plan.parcels + '개 소포 · 최종 ' + plan.last_delivery_day + '일'));
    const bar = element('span', 'cost-bar');
    bar.setAttribute('aria-hidden', 'true');
    const shipping = element('i', 'shipping');
    const delay = element('i', 'delay');
    shipping.style.width = (plan.shipping_cost / max * 100) + '%';
    delay.style.width = (plan.delay_cost / max * 100) + '%';
    bar.append(shipping, delay);
    card.append(bar);
    card.append(element('span', 'cost-split', '배송 ' + won(plan.shipping_cost) + ' · 지연 ' + won(plan.delay_cost)));
    card.addEventListener('click', () => {
      selected = plan.method;
      renderPlans();
      renderShipments();
      $('plans').children[ current.plans.findIndex(p => p.method === selected) ].focus();
    });
    return card;
  }));
}

function renderShipments() {
  const plan = current.plans.find(p => p.method === selected);
  $('selected-plan').textContent = names[plan.method] + ' · ' + plan.parcels + '개 소포 · 지연 상품 ' + plan.late_units + '개';
  $('shipments').replaceChildren(...plan.shipments.map(shipment => {
    const row = element('div', 'shipment');
    const heading = element('div', 'shipment-head');
    heading.append(element('strong', '', shipment.warehouse),
      element('span', 'arrival', shipment.days + '일 도착'));
    const items = shipment.items.map(item => item.sku + ' × ' + item.quantity).join(' · ');
    row.append(heading, element('p', 'shipment-items', items),
      element('p', 'shipment-cost', '배송 ' + won(shipment.shipping_cost) + ' · 지연 ' + won(shipment.delay_cost)));
    return row;
  }));
}

function renderInventory() {
  const items = current.order.items;
  const units = items.reduce((sum, item) => sum + item.quantity, 0);
  $('order-count').textContent = items.length + '종 · ' + units + '개';
  $('order-items').textContent = items.map(item => item.sku + ' × ' + item.quantity).join(' · ');
  const header = element('tr');
  for (const label of ['상품', '주문', ...current.warehouses.map(w => w.code)]) {
    const cell = element('th', '', label); cell.scope = 'col'; header.append(cell);
  }
  const head = element('thead'); head.append(header);
  const body = element('tbody');
  for (const item of items) {
    const row = element('tr');
    row.append(element('th', '', item.sku), element('td', '', item.quantity));
    for (const w of current.warehouses) row.append(element('td', '', w.stock[item.sku] || 0));
    body.append(row);
  }
  $('stock-table').replaceChildren(head, body);
}

function render() {
  const profile = $('profile').value;
  const key = [profile, $('seed').value, $('deadline').value].join(':');
  current = window.PARCELSPLIT_DEMOS[key];
  if (!current) throw new Error('선택한 예제 데이터가 없습니다.');
  $('profile-note').textContent = profiles[profile];
  $('summary').textContent = '표본 ' + current.seed + ' · 약속 ' + current.order.deadline + '일 · 총비용은 배송비와 지연 비용의 합입니다.';
  renderPlans(); renderShipments(); renderInventory();
}

function reset() {
  $('profile').value = 'balanced';
  $('deadline').value = '3';
  selected = 'optimal';
  document.querySelector('.inventory details').open = false;
  setSeeds(44);
  render();
}

$('profile').addEventListener('change', () => {
  const seed = $('seed').value;
  $('deadline').value = $('profile').value === 'urgent' ? '2' : '3';
  setSeeds(seed);
  render();
});
for (const id of ['deadline', 'seed']) $(id).addEventListener('change', render);
$('next').addEventListener('click', () => {
  const select = $('seed');
  select.selectedIndex = (select.selectedIndex + 1) % select.options.length;
  render();
});
$('reset').addEventListener('click', reset);
reset();
