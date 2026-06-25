const fs = require('fs');
let html = fs.readFileSync('index.html', 'utf8');

const newRightPanel = `<aside class="right-panel">

    <!-- Tab Bar: switch between sections -->
    <div class="rp-tabs">
      <button class="rp-tab active" data-rptab="orderbook" title="盘口">📊</button>
      <button class="rp-tab" data-rptab="stats" title="统计">📈</button>
      <button class="rp-tab" data-rptab="settings" title="设置">⚙</button>
      <button class="rp-tab" data-rptab="context" title="上下文">🧠</button>
    </div>

    <!-- Panel 1: Order Book (五档盘口) -->
    <div class="rp-panel active" id="rp-orderbook">
      <div class="rp-sectitle">五档盘口 <span class="rp-subtitle">SH.600519</span></div>

      <!-- Asks (卖盘) -->
      <div class="ob-asks">
        <div class="ob-row ob-ask">
          <span class="ob-level">卖五</span>
          <span class="ob-price down">1688.50</span>
          <span class="ob-vol">1,200</span>
          <div class="ob-bar ob-bar-ask" style="width:45%"></div>
        </div>
        <div class="ob-row ob-ask">
          <span class="ob-level">卖四</span>
          <span class="ob-price down">1688.00</span>
          <span class="ob-vol">850</span>
          <div class="ob-bar ob-bar-ask" style="width:32%"></div>
        </div>
        <div class="ob-row ob-ask">
          <span class="ob-level">卖三</span>
          <span class="ob-price down">1687.50</span>
          <span class="ob-vol">620</span>
          <div class="ob-bar ob-bar-ask" style="width:23%"></div>
        </div>
        <div class="ob-row ob-ask">
          <span class="ob-level">卖二</span>
          <span class="ob-price down">1687.00</span>
          <span class="ob-vol">1,580</span>
          <div class="ob-bar ob-bar-ask" style="width:60%"></div>
        </div>
        <div class="ob-row ob-ask">
          <span class="ob-level">卖一</span>
          <span class="ob-price down">1686.50</span>
          <span class="ob-vol">2,340</span>
          <div class="ob-bar ob-bar-ask" style="width:88%"></div>
        </div>
      </div>

      <!-- Spread -->
      <div class="ob-spread">
        <span class="ob-current-price up">1687.20</span>
        <span class="ob-change up">+2.3%  (+38.20)</span>
      </div>

      <!-- Bids (买盘) -->
      <div class="ob-bids">
        <div class="ob-row ob-bid">
          <span class="ob-level">买一</span>
          <span class="ob-price up">1686.00</span>
          <span class="ob-vol">1,980</span>
          <div class="ob-bar ob-bar-bid" style="width:75%"></div>
        </div>
        <div class="ob-row ob-bid">
          <span class="ob-level">买二</span>
          <span class="ob-price up">1685.50</span>
          <span class="ob-vol">1,120</span>
          <div class="ob-bar ob-bar-bid" style="width:42%"></div>
        </div>
        <div class="ob-row ob-bid">
          <span class="ob-level">买三</span>
          <span class="ob-price up">1685.00</span>
          <span class="ob-vol">890</span>
          <div class="ob-bar ob-bar-bid" style="width:33%"></div>
        </div>
        <div class="ob-row ob-bid">
          <span class="ob-level">买四</span>
          <span class="ob-price up">1684.50</span>
          <span class="ob-vol">650</span>
          <div class="ob-bar ob-bar-bid" style="width:24%"></div>
        </div>
        <div class="ob-row ob-bid">
          <span class="ob-level">买五</span>
          <span class="ob-price up">1684.00</span>
          <span class="ob-vol">420</span>
          <div class="ob-bar ob-bar-bid" style="width:16%"></div>
        </div>
      </div>

      <!-- Quick Trade -->
      <div class="ob-quick-trade">
        <div class="ob-qt-row">
          <input class="ob-qt-input" type="number" value="100" min="100" step="100">
          <button class="ob-qt-btn ob-qt-buy">买入</button>
          <button class="ob-qt-btn ob-qt-sell">卖出</button>
        </div>
      </div>
    </div>

    <!-- Panel 2: Trading Stats -->
    <div class="rp-panel" id="rp-stats">
      <div class="rp-sectitle">交易统计 <span class="rp-subtitle">今日</span></div>

      <div class="ts-grid">
        <div class="ts-item">
          <span class="ts-label">开盘</span>
          <span class="ts-value">1685.00</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">最高</span>
          <span class="ts-value up">1692.80</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">最低</span>
          <span class="ts-value down">1678.50</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">昨收</span>
          <span class="ts-value">1649.00</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">成交量</span>
          <span class="ts-value">12.8万手</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">成交额</span>
          <span class="ts-value">21.6亿</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">换手率</span>
          <span class="ts-value">0.32%</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">市盈率</span>
          <span class="ts-value">32.5</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">总市值</span>
          <span class="ts-value">2.12万亿</span>
        </div>
        <div class="ts-item">
          <span class="ts-label">涨跌额</span>
          <span class="ts-value up">+38.20</span>
        </div>
      </div>

      <div class="rp-sectitle" style="margin-top:12px;">分时成交</div>
      <div class="tick-list">
        <div class="tick-item">
          <span class="tick-time">14:28:15</span>
          <span class="tick-price up">1687.20</span>
          <span class="tick-vol">+12</span>
          <span class="tick-type tick-bid">买</span>
        </div>
        <div class="tick-item">
          <span class="tick-time">14:28:12</span>
          <span class="tick-price up">1687.00</span>
          <span class="tick-vol">+8</span>
          <span class="tick-type tick-bid">买</span>
        </div>
        <div class="tick-item">
          <span class="tick-time">14:28:09</span>
          <span class="tick-price down">1686.50</span>
          <span class="tick-vol">-15</span>
          <span class="tick-type tick-ask">卖</span>
        </div>
        <div class="tick-item">
          <span class="tick-time">14:28:06</span>
          <span class="tick-price up">1686.80</span>
          <span class="tick-vol">+5</span>
          <span class="tick-type tick-bid">买</span>
        </div>
        <div class="tick-item">
          <span class="tick-time">14:28:03</span>
          <span class="tick-price down">1686.20</span>
          <span class="tick-vol">-20</span>
          <span class="tick-type tick-ask">卖</span>
        </div>
      </div>
    </div>

    <!-- Panel 3: Settings + Notes -->
    <div class="rp-panel" id="rp-settings">
      <div class="rp-sectitle">全局设置</div>
      <div class="settings-grid">
        <div class="set-row">
          <span class="set-label">深色模式</span>
          <div class="set-toggle on"></div>
        </div>
        <div class="set-row">
          <span class="set-label">实时推送</span>
          <div class="set-toggle on"></div>
        </div>
        <div class="set-row">
          <span class="set-label">声音提醒</span>
          <div class="set-toggle"></div>
        </div>
        <div class="set-row">
          <span class="set-label">OpenD 连接</span>
          <div class="set-toggle on"></div>
        </div>
      </div>

      <div class="rp-sectitle" style="margin-top:12px;">快速笔记</div>
      <div class="note-row">
        <input class="note-inp" type="text" placeholder="添加笔记...">
        <button class="note-add">+</button>
      </div>
      <div class="note-list">
        <div class="note-item">
          京东方A突破7元压力位，量能配合良好
          <div class="note-item-meta"><span class="note-ts">14:28</span></div>
        </div>
        <div class="note-item">
          白酒板块午后异动，关注茅台带动效应
          <div class="note-item-meta"><span class="note-ts">14:25</span></div>
        </div>
        <div class="note-item">
          北向资金连续3日净流入，市场情绪回暖
          <div class="note-item-meta"><span class="note-ts">13:52</span></div>
        </div>
      </div>
    </div>

    <!-- Panel 4: Smart Context -->
    <div class="rp-panel" id="rp-context">
      <div class="rp-sectitle">
        智能上下文
        <span class="dp-tag dt-blue" style="margin-left:auto;font-size:10px;padding:1px 6px;">market-data</span>
      </div>
      <div class="ctx-list">
        <div class="ctx-item">
          <div class="ctx-title">白酒板块午后拉升，贵州茅台涨超2%</div>
          <div class="ctx-meta">
            <span class="ctx-src">财联社</span>
            <span class="ctx-tag ct-blue">行业</span>
            <span class="ctx-timestamp">14:25</span>
          </div>
        </div>
        <div class="ctx-item">
          <div class="ctx-title">北向资金今日净买入42.6亿元，连续3日净流入</div>
          <div class="ctx-meta">
            <span class="ctx-src">东方财富</span>
            <span class="ctx-tag ct-purple">资金</span>
            <span class="ctx-timestamp">13:50</span>
          </div>
        </div>
        <div class="ctx-item">
          <div class="ctx-title">面板显示半导体设备国产替代加速</div>
          <div class="ctx-meta">
            <span class="ctx-src">证券时报</span>
            <span class="ctx-tag ct-blue">科技</span>
            <span class="ctx-timestamp">09:15</span>
          </div>
        </div>
      </div>
    </div>

  </aside>`;

// Find and replace
const startMarker = '<!-- Global Settings -->';
const endMarker = '</aside>';

const startIdx = html.indexOf(startMarker);
if (startIdx === -1) {
  console.log('ERROR: start marker not found');
  process.exit(1);
}

const endIdx = html.indexOf(endMarker, startIdx);
if (endIdx === -1) {
  console.log('ERROR: end marker not found');
  process.exit(1);
}

// Include the comment line before <!-- Global Settings -->
const actualStart = html.lastIndexOf('\n', startIdx - 1) + 1;

const newHtml = html.substring(0, actualStart) + newRightPanel + html.substring(endIdx + endMarker.length);
fs.writeFileSync('index.html', newHtml, 'utf8');
console.log('SUCCESS: Right panel updated');
console.log('Old size:', html.length, 'bytes');
console.log('New size:', newHtml.length, 'bytes');
