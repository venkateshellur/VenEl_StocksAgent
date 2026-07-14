document.addEventListener('DOMContentLoaded', () => {
    const eulaModal = document.getElementById('eula-modal');
    const acceptBtn = document.getElementById('accept-btn');
    const mainContainer = document.getElementById('main-container');

    // EULA Acceptance
    acceptBtn.addEventListener('click', () => {
        eulaModal.classList.add('hidden');
        mainContainer.classList.remove('hidden');
        
        // Auto-load top performing stock if input is empty
        if (!tickerInput.value.trim()) {
            loadTopGainer();
        }
    });

    async function loadTopGainer() {
        try {
            // Show some indication? Maybe put a placeholder in the input
            tickerInput.placeholder = "Finding top gainer...";
            const res = await fetch('/api/top_gainer');
            if (res.ok) {
                const data = await res.json();
                if (data.success && data.ticker) {
                    tickerInput.value = data.ticker;
                    analyzeBtn.click();
                } else {
                    tickerInput.placeholder = "Search tickers (e.g. AAPL)...";
                }
            }
        } catch (err) {
            console.error("Failed to load top gainer:", err);
            tickerInput.placeholder = "Search tickers (e.g. AAPL)...";
        }
    }

    // Launch Console
    document.getElementById('launch-console-btn').addEventListener('click', async () => {
        try {
            await fetch('/api/launch_console', { method: 'POST' });
        } catch (e) {
            console.error("Failed to launch console:", e);
        }
    });

    const analyzeBtn = document.getElementById('analyze-btn');
    const tickerInput = document.getElementById('ticker-input');
    const getSelectedPeriod = () => document.querySelector('input[name="chart-period"]:checked')?.value || '1y';
    const getSelectedPredictHorizon = () => parseInt(document.querySelector('input[name="predict-horizon"]:checked')?.value || '14');
    const loader = document.getElementById('loader');

    const chartsWrapper = document.getElementById('charts-wrapper');
    const chartsContainer = document.getElementById('charts-container');
    const predictContainer = document.getElementById('predict-container');
    const analysisContainer = document.getElementById('analysis-container');
    const chatContainer = document.getElementById('chat-container');
    const chatFab = document.getElementById('chat-fab');
    const closeChatBtn = document.getElementById('close-chat-btn');
    const analysisContent = document.getElementById('analysis-content');

    let chartInstance = null;
    let predictChartInstance = null;
    let currentStockData = null;
    let refreshIntervalId = null;

    const tickerList = document.getElementById('ticker-list');
    let currentSidebarTickers = new Set();

    const sma20Toggle = document.getElementById('sma20-toggle');
    const sma50Toggle = document.getElementById('sma50-toggle');
    const macdToggle = document.getElementById('macd-toggle');
    const rsiToggle = document.getElementById('rsi-toggle');
    const liveRefreshToggle = document.getElementById('live-refresh-toggle');

    const newsContainer = document.getElementById('news-container');
    const newsFeed = document.getElementById('news-feed');

    sma20Toggle.addEventListener('change', () => { if (currentStockData) renderChart(currentStockData); });
    sma50Toggle.addEventListener('change', () => { if (currentStockData) renderChart(currentStockData); });
    macdToggle.addEventListener('change', () => { if (currentStockData) renderChart(currentStockData); });
    rsiToggle.addEventListener('change', () => { if (currentStockData) renderChart(currentStockData); });

    document.querySelectorAll('.collapsible-header').forEach(header => {
        header.addEventListener('click', () => {
            const stockContent = document.getElementById('stock-chart-content');
            const predictContent = document.getElementById('predict-chart-content');
            const headers = document.querySelectorAll('.collapsible-header span');
            
            if (stockContent && predictContent) {
                const isHidden = stockContent.classList.contains('hidden');
                
                if (isHidden) {
                    stockContent.classList.remove('hidden');
                    predictContent.classList.remove('hidden');
                    headers.forEach(span => span.textContent = '▼');
                } else {
                    stockContent.classList.add('hidden');
                    predictContent.classList.add('hidden');
                    headers.forEach(span => span.textContent = '▶');
                }
            }
        });
    });

    chatFab.addEventListener('click', () => {
        chatContainer.classList.toggle('hidden');
    });

    closeChatBtn.addEventListener('click', () => {
        chatContainer.classList.add('hidden');
    });

    liveRefreshToggle.addEventListener('change', (e) => {
        if (e.target.checked) {
            if (getSelectedPeriod() !== '1d') {
                const overlay = document.getElementById('chart-message-overlay');
                if (overlay) {
                    overlay.textContent = "Live Refresh is best with '1 Day' period";
                    overlay.classList.remove('hidden');
                    overlay.style.opacity = '1';
                    setTimeout(() => {
                        overlay.style.opacity = '0';
                        setTimeout(() => overlay.classList.add('hidden'), 500);
                    }, 4000);
                }
            }
            // Start silent polling
            refreshIntervalId = setInterval(async () => {
                const rawTickers = tickerInput.value.trim();
                if (!rawTickers) return;
                const tickers = rawTickers.split(',').map(t => t.trim().toUpperCase());

                try {
                    const res = await fetch('/api/analyze/data', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ tickers, period: getSelectedPeriod() })
                    });

                    const predictRes = await fetch('/api/predict', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ ticker: tickers[0], days: getSelectedPredictHorizon() })
                    });

                    if (!res.ok) {
                        const err = await res.json();
                        throw new Error(err.detail || "Failed to analyze");
                    }
                    
                    const data = await res.json();
                    let predictData = null;
                    if (predictRes.ok) {
                        predictData = await predictRes.json();
                    }

                    const stockData = data.data;
                    currentStockData = stockData;

                    renderChart(stockData);
                    if (predictData && !predictData.error) {
                        renderPredictChart(predictData, tickers[0]);
                    }
                    loadTickers(); // Quietly refresh the sidebar prices
                } catch (e) {
                    console.error("Live refresh failed:", e);
                }
            }, 5000);
        } else {
            if (refreshIntervalId) {
                clearInterval(refreshIntervalId);
            }
        }
    });

    // Event listener for timeline controls to refetch charts without re-analyzing LLM
    const timelineRadios = document.querySelectorAll('input[name="chart-period"]');
    timelineRadios.forEach(radio => {
        radio.addEventListener('change', async (e) => {
            const rawTickers = tickerInput.value.trim();
            if (!rawTickers) return;
            const tickers = rawTickers.split(',').map(t => t.trim().toUpperCase());
            const period = e.target.value;

            try {
                // Show loader or loading state on chart? Maybe just a subtle indicator.
                const overlay = document.getElementById('chart-message-overlay');
                if (overlay) {
                    overlay.textContent = "Loading " + period + " data...";
                    overlay.classList.remove('hidden');
                    overlay.style.opacity = '1';
                }

                const res = await fetch('/api/analyze/data', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ tickers, period })
                });

                const predictRes = await fetch('/api/predict', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ ticker: tickers[0], days: getSelectedPredictHorizon() })
                });

                if (overlay) {
                    overlay.style.opacity = '0';
                    setTimeout(() => overlay.classList.add('hidden'), 500);
                }

                if (res.ok && predictRes.ok) {
                    const data = await res.json();
                    const predictData = await predictRes.json();
                    if (data.success) {
                        renderChart(data.data);
                        if (predictData && !predictData.error) {
                            renderPredictChart(predictData, tickers[0]);
                        }
                    }
                }
            } catch (err) {
                console.error("Failed to fetch new timeline data:", err);
            }
        });
    });

    const predictRadios = document.querySelectorAll('input[name="predict-horizon"]');
    predictRadios.forEach(radio => {
        radio.addEventListener('change', async (e) => {
            const rawTickers = tickerInput.value.trim();
            if (!rawTickers) return;
            const tickers = rawTickers.split(',').map(t => t.trim().toUpperCase());
            const days = parseInt(e.target.value);

            try {
                // Show a small loading state on predict chart
                const overlay = document.getElementById('predict-message-overlay');
                if (overlay) {
                    overlay.textContent = "Predicting " + days + " days...";
                    overlay.classList.remove('hidden');
                    overlay.style.opacity = '1';
                }

                const predictRes = await fetch('/api/predict', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ ticker: tickers[0], days })
                });

                if (overlay) {
                    overlay.style.opacity = '0';
                    setTimeout(() => overlay.classList.add('hidden'), 500);
                }

                if (predictRes.ok) {
                    const predictData = await predictRes.json();
                    if (predictData && !predictData.error) {
                        renderPredictChart(predictData, tickers[0]);
                    }
                }
            } catch (err) {
                console.error("Failed to fetch new prediction data:", err);
            }
        });
    });

    [sma20Toggle, sma50Toggle, macdToggle, rsiToggle].forEach(t => { t.addEventListener('change', () => { if (currentStockData) renderChart(currentStockData); }); });

    function addTickerToSidebar(symbol, name, price, previousClose, prepend = false) {
        if (currentSidebarTickers.has(symbol)) return;
        currentSidebarTickers.add(symbol);

        let changeHtml = '';
        if (previousClose && previousClose > 0) {
            const p = parseFloat(price.replace('$', ''));
            const diff = p - previousClose;
            const pct = (diff / previousClose) * 100;
            const sign = diff >= 0 ? '+' : '';
            const colorClass = diff >= 0 ? 'text-success' : 'text-danger';
            changeHtml = `<span class="ticker-change ${colorClass}">${sign}${diff.toFixed(2)} (${sign}${pct.toFixed(2)}%)</span>`;
        }

        const div = document.createElement('div');
        div.className = 'ticker-item';
        div.innerHTML = `
            <div style="display: flex; flex-direction: column; text-align: left; max-width: 60%;">
                <span class="ticker-symbol">${symbol}</span>
                <span class="ticker-name">${name}</span>
            </div>
            <div class="ticker-price-info">
                <span class="ticker-price">${price}</span>
                ${changeHtml}
            </div>
        `;

        div.addEventListener('click', () => {
            tickerInput.value = symbol;
            analyzeBtn.click();
        });

        if (prepend && tickerList.firstChild) {
            tickerList.insertBefore(div, tickerList.firstChild);
        } else {
            tickerList.appendChild(div);
        }
    }

    // Load Sidebar Tickers
    async function loadTickers() {
        try {
            const res = await fetch('/api/tickers');
            const tickers = await res.json();
            tickerList.innerHTML = '';
            currentSidebarTickers.clear();

            for (const [symbol, info] of Object.entries(tickers)) {
                addTickerToSidebar(symbol, info.name, `$${parseFloat(info.price).toFixed(2)}`, info.previous_close);
            }
        } catch (e) {
            console.error("Failed to load tickers:", e);
        }
    }

    loadTickers();

    analyzeBtn.addEventListener('click', async () => {
        const rawTickers = tickerInput.value.trim();
        if (!rawTickers) return alert("Please enter at least one ticker.");

        const tickers = rawTickers.split(',').map(t => t.trim().toUpperCase());
        const period = getSelectedPeriod();

        // Setup default live refresh behavior
        liveRefreshToggle.checked = true;
        if (refreshIntervalId) clearInterval(refreshIntervalId);
        if (predictChartInstance) predictChartInstance.destroy();

        // UI Reset
        chartsWrapper.classList.remove('hidden');
        document.getElementById('suggestions-wrapper').classList.add('hidden');
        analysisContainer.classList.remove('hidden');
        newsContainer.classList.remove('hidden');
        chatFab.classList.add('hidden');
        document.getElementById('chat-history').innerHTML = '';
        loader.classList.remove('hidden');

        function renderNews(newsItems) {
            newsFeed.innerHTML = '';
            if (!newsItems || newsItems.length === 0) {
                newsFeed.innerHTML = '<p style="color: var(--text-muted); font-size: 0.9rem;">No recent news found.</p>';
                return;
            }

            newsItems.forEach(item => {
                const dateStr = item.pubDate ? new Date(item.pubDate).toLocaleString() : '';
                const html = `
                    <a href="${item.url || '#'}" target="_blank" class="news-item">
                        <h3 class="news-title">${item.title}</h3>
                        <p class="news-summary">${item.summary}</p>
                        <div class="news-meta">
                            <span class="news-publisher">${item.publisher}</span>
                            <span>${dateStr}</span>
                        </div>
                    </a>
                `;
                newsFeed.innerHTML += html;
            });
        }

        try {
            const res = await fetch('/api/analyze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ tickers, period })
            });
            const predictRes = await fetch('/api/predict', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ticker: tickers[0], days: getSelectedPredictHorizon() })
            });

            if (!res.ok) throw new Error("Analysis failed");
            const data = await res.json();
            
            let predictData = null;
            if (predictRes.ok) {
                predictData = await predictRes.json();
            }

            currentStockData = data.data;
            renderChart(currentStockData);

            if (predictData && !predictData.error) {
                renderPredictChart(predictData, tickers[0]);
            }
            
            // Fire and forget the suggestions fetch
            fetchAndRenderSuggestions(tickers[0]);

            // Dynamically add searched tickers to the sidebar
            for (const [ticker, stockData] of Object.entries(data.data)) {
                if (!currentSidebarTickers.has(ticker)) {
                    const priceFormatted = `$${parseFloat(stockData.price).toFixed(2)}`;
                    const name = stockData.name || ticker;
                    addTickerToSidebar(ticker, name, priceFormatted, stockData.previous_close, true); // prepend=true
                }
            }

            // Render markdown analysis with beautiful custom badges
            let rawAnalysis = data.analysis;
            rawAnalysis = rawAnalysis.replace(/\[BUY ([^\]]+)\]/g, '<span class="badge badge-buy">BUY $1</span>');
            rawAnalysis = rawAnalysis.replace(/\[SELL ([^\]]+)\]/g, '<span class="badge badge-sell">SELL $1</span>');
            rawAnalysis = rawAnalysis.replace(/\[HOLD ([^\]]+)\]/g, '<span class="badge badge-hold">HOLD $1</span>');

            if (rawAnalysis.includes("## Highlights")) {
                let accordionHtml = "";
                
                // Separate the disclaimer if present
                let disclaimerStr = "";
                if (rawAnalysis.includes("***\nDISCLAIMER:")) {
                    const parts = rawAnalysis.split("***\nDISCLAIMER:");
                    rawAnalysis = parts[0];
                    disclaimerStr = "\n\n***\nDISCLAIMER:" + parts[1];
                }

                const blocks = rawAnalysis.split("## ");
                const introBlock = blocks.shift(); 
                if (introBlock && introBlock.trim()) {
                    accordionHtml += `<div style="margin-bottom: 16px;">${marked.parse(introBlock)}</div>`;
                }

                let renderedCount = 0;
                blocks.forEach((block) => {
                    const firstNewline = block.indexOf("\n");
                    if (firstNewline > -1) {
                        const title = block.substring(0, firstNewline).trim();
                        const content = block.substring(firstNewline + 1).trim();
                        
                        const isNoData = content.length === 0 || content.toLowerCase() === "n/a" || content.toLowerCase() === "no data available";
                        if (!isNoData) {
                            const isOpen = renderedCount === 0 ? "open" : "";
                            
                            accordionHtml += `
                                <details class="analysis-accordion" ${isOpen}>
                                    <summary class="analysis-accordion-summary">${title}</summary>
                                    <div class="analysis-accordion-content">
                                        ${marked.parse(content)}
                                    </div>
                                </details>
                            `;
                            renderedCount++;
                        }
                    }
                });

                if (disclaimerStr) {
                    accordionHtml += `<div style="margin-top: 16px; font-size: 0.85em; opacity: 0.7;">${marked.parse(disclaimerStr)}</div>`;
                }

                analysisContent.innerHTML = accordionHtml;

                // Exclusive accordion behavior
                const accordions = analysisContent.querySelectorAll('.analysis-accordion');
                accordions.forEach((acc) => {
                    acc.addEventListener('toggle', () => {
                        if (acc.open) {
                            accordions.forEach((other) => {
                                if (other !== acc && other.open) {
                                    other.removeAttribute('open');
                                }
                            });
                        }
                    });
                });
            } else {
                analysisContent.innerHTML = marked.parse(rawAnalysis);
            }

            // Render Live News
            const firstTickerData = Object.values(data.data)[0];
            if (firstTickerData && firstTickerData.recent_news) {
                renderNews(firstTickerData.recent_news);
            }

            // Show sections
            chartsWrapper.classList.remove('hidden');
            analysisContainer.classList.remove('hidden');
            newsContainer.classList.remove('hidden');
            
            // Show FAB and open chat automatically
            chatFab.classList.remove('hidden');
            chatContainer.classList.remove('hidden');

            // Trigger auto-refresh if checked
            if (liveRefreshToggle.checked) {
                liveRefreshToggle.dispatchEvent(new Event('change'));
            }

            // Add an initial greeting to the chat
            addChatBubble(`I have finished analyzing ${tickers}. Let me know if you have any questions!`, 'ai');

        } catch (e) {
            alert("Error: " + e.message);
        } finally {
            loader.classList.add('hidden');
        }
    });

    function renderChart(stockData) {
        const ctx = document.getElementById('stockChart').getContext('2d');
        if (chartInstance) chartInstance.destroy();

        const datasets = [];
        const colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'];

        let labels = [];
        let i = 0;

        for (const [ticker, data] of Object.entries(stockData)) {
            const dates = Object.keys(data.historical_data);
            if (dates.length > labels.length) labels = dates; // use longest date array

            const prices = Object.values(data.historical_data);
            const labelName = data.name && data.name !== ticker ? `${ticker} - ${data.name}` : ticker;

            datasets.push({
                label: labelName,
                data: prices,
                borderColor: colors[i % colors.length],
                backgroundColor: colors[i % colors.length] + '33',
                fill: true,
                tension: 0.4
            });

            if (sma20Toggle.checked && data.sma20_data) {
                datasets.push({
                    label: `${ticker} SMA 20`,
                    data: data.sma20_data,
                    borderColor: 'rgba(255, 255, 255, 0.5)',
                    borderDash: [5, 5],
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: false
                });
            }

            if (sma50Toggle.checked && data.sma50_data) {
                datasets.push({
                    label: `${ticker} SMA 50`,
                    data: data.sma50_data,
                    borderColor: 'rgba(255, 255, 255, 0.2)',
                    borderDash: [2, 2],
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: false,
                    yAxisID: 'y'
                });
            }

            if (macdToggle.checked && data.macd_line && data.macd_signal) {
                datasets.push({
                    label: `${ticker} MACD Line`,
                    data: data.macd_line,
                    borderColor: '#3b82f6',
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: false,
                    yAxisID: 'y1'
                });
                datasets.push({
                    label: `${ticker} Signal Line`,
                    data: data.macd_signal,
                    borderColor: '#f59e0b',
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: false,
                    yAxisID: 'y1'
                });
            }

            if (rsiToggle.checked && data.rsi_data) {
                datasets.push({
                    label: `${ticker} RSI`,
                    data: data.rsi_data,
                    borderColor: '#8b5cf6',
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: false,
                    yAxisID: 'y2'
                });
            }
            i++;
        }

        chartInstance = new Chart(ctx, {
            type: 'line',
            data: { labels, datasets },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { labels: { color: '#fff' } }
                },
                scales: {
                    x: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.1)' } },
                    y: { 
                        type: 'linear', 
                        display: true, 
                        position: 'left',
                        ticks: { color: '#94a3b8' }, 
                        grid: { color: 'rgba(255,255,255,0.1)' } 
                    },
                    y1: {
                        type: 'linear',
                        display: macdToggle.checked,
                        position: 'right',
                        ticks: { color: '#3b82f6' },
                        grid: { drawOnChartArea: false }
                    },
                    y2: {
                        type: 'linear',
                        display: rsiToggle.checked,
                        position: 'right',
                        min: 0,
                        max: 100,
                        ticks: { color: '#8b5cf6' },
                        grid: { drawOnChartArea: false }
                    }
                }
            }
        });
    }

    // Chat functionality
    const chatBtn = document.getElementById('chat-btn');
    const chatInput = document.getElementById('chat-input');
    const chatHistory = document.getElementById('chat-history');

    chatBtn.addEventListener('click', async () => {
        const msg = chatInput.value.trim();
        if (!msg) return;

        chatInput.value = '';
        addChatBubble(msg, 'user');

        try {
            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: msg })
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail);

            addChatBubble(marked.parse(data.response), 'ai');
        } catch (e) {
            addChatBubble("Error: " + e.message, 'ai');
        }
    });

    chatInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') chatBtn.click();
    });

    function addChatBubble(htmlContent, sender) {
        const wrapper = document.createElement('div');
        wrapper.style.display = 'flex';
        wrapper.style.flexDirection = 'column';
        wrapper.style.alignSelf = sender === 'user' ? 'flex-end' : 'flex-start';
        wrapper.style.maxWidth = '85%';

        const label = document.createElement('span');
        label.style.fontSize = '0.75rem';
        label.style.color = 'var(--text-muted)';
        label.style.marginBottom = '4px';
        label.style.alignSelf = sender === 'user' ? 'flex-end' : 'flex-start';
        label.textContent = sender === 'user' ? 'You' : 'GurAnsh';

        const div = document.createElement('div');
        div.className = `chat-msg ${sender}`;

        // Remove individual max-width and align-self from the inner div since the wrapper handles it
        div.style.maxWidth = '100%';
        div.style.alignSelf = 'stretch';

        if (sender === 'user') {
            div.textContent = htmlContent;
        } else {
            // Remove margin from paragraphs inside AI response for neatness
            div.innerHTML = htmlContent;
            div.querySelectorAll('p').forEach(p => {
                p.style.margin = '0';
                p.style.padding = '0';
            });
        }

        wrapper.appendChild(label);
        wrapper.appendChild(div);
        chatHistory.appendChild(wrapper);
        chatHistory.scrollTop = chatHistory.scrollHeight;
    }

    function renderPredictChart(predictData, ticker) {
        if (predictChartInstance) predictChartInstance.destroy();
        const ctx = document.getElementById('predictChart').getContext('2d');

        predictChartInstance = new Chart(ctx, {
            type: 'line',
            data: {
                labels: predictData.dates,
                datasets: [{
                    label: `${ticker} Projected Trend`,
                    data: predictData.prices,
                    borderColor: '#f59e0b', // amber warning color
                    borderWidth: 2,
                    borderDash: [5, 5], // Dotted line
                    pointRadius: 3,
                    fill: false,
                    tension: 0.1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { labels: { color: '#fff' } }
                },
                scales: {
                    x: { ticks: { color: '#bbb' } },
                    y: { ticks: { color: '#bbb' } }
                }
            }
        });
    }

});

    async function fetchAndRenderSuggestions(ticker) {
        const suggestionsWrapper = document.getElementById('suggestions-wrapper');
        const container = document.getElementById('suggestions-container');
        
        suggestionsWrapper.classList.add('hidden');
        container.innerHTML = '<span style="color: var(--text-muted);">Calculating consensus signals...</span>';
        
        try {
            suggestionsWrapper.classList.remove('hidden');
            const res = await fetch('/api/suggestions', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ticker })
            });
            
            if (res.ok) {
                const data = await res.json();
                container.innerHTML = '';
                
                if (data.error) {
                    container.innerHTML = `<span style="color: var(--danger);">${data.error}</span>`;
                    return;
                }
                
                let count = 0;
                for (const [horizon, signal] of Object.entries(data)) {
                    if (signal === "N/A") continue;
                    count++;
                    let iconHtml = '';
                    if (signal === 'BUY') {
                        iconHtml = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"></polyline><polyline points="16 7 22 7 22 13"></polyline></svg>';
                    } else if (signal === 'SELL') {
                        iconHtml = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 17 13.5 8.5 8.5 13.5 2 7"></polyline><polyline points="16 17 22 17 22 11"></polyline></svg>';
                    } else {
                        iconHtml = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"></line></svg>';
                    }

                    const card = document.createElement('div');
                    card.className = `suggestion-card card-${signal}`;
                    card.innerHTML = `
                        <div class="suggestion-content">
                            <div class="suggestion-horizon">${horizon}</div>
                            <div class="suggestion-signal signal-${signal}">${signal}</div>
                        </div>
                        <div class="suggestion-icon signal-${signal}">
                            ${iconHtml}
                        </div>
                    `;
                    container.appendChild(card);
                }
                if(count === 0) {
                     suggestionsWrapper.classList.add('hidden');
                }
            } else {
                suggestionsWrapper.classList.add('hidden');
            }
        } catch (e) {
            console.error("Suggestions error:", e);
            suggestionsWrapper.classList.add('hidden');
        }
    }
