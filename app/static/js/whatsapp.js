/**
 * AltIQ - WhatsApp Click Tracking
 * Attribution tracking for CTA clicks
 */

(function() {
    'use strict';

    // ──────────────────────────────────────────────────────────────
    // Configuration
    // ──────────────────────────────────────────────────────────────

    const TRACKING_ENDPOINT = '/api/analytics/whatsapp-click'; // Optional endpoint
    const STORAGE_KEY = 'altiq_wa_clicks';

    // ──────────────────────────────────────────────────────────────
    // Click Tracking
    // ──────────────────────────────────────────────────────────────

    function trackWhatsAppClick(context, element) {
        const data = {
            context: context,
            timestamp: new Date().toISOString(),
            url: window.location.href,
            referrer: document.referrer,
            userAgent: navigator.userAgent,
            screenWidth: window.screen.width,
            screenHeight: window.screen.height,
            viewportWidth: window.innerWidth,
            viewportHeight: window.innerHeight
        };

        // Add element position data
        if (element) {
            const rect = element.getBoundingClientRect();
            data.elementPosition = {
                x: rect.left + window.scrollX,
                y: rect.top + window.scrollY,
                width: rect.width,
                height: rect.height
            };
        }

        // Store locally for debugging
        storeClickLocally(data);

        // Send to server (fire and forget)
        sendToServer(data);

        // Track with analytics providers
        trackWithAnalytics(context, data);

        return data;
    }

    function storeClickLocally(data) {
        try {
            const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
            stored.push(data);
            // Keep only last 50 clicks
            if (stored.length > 50) stored.shift();
            localStorage.setItem(STORAGE_KEY, JSON.stringify(stored));
        } catch (e) {
            console.warn('Failed to store WhatsApp click:', e);
        }
    }

    function sendToServer(data) {
        if (!TRACKING_ENDPOINT) return;

        fetch(TRACKING_ENDPOINT, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data),
            keepalive: true
        }).catch(err => {
            console.debug('WhatsApp click tracking failed:', err);
        });
    }

    function trackWithAnalytics(context, data) {
        // Google Analytics 4
        if (typeof gtag === 'function') {
            gtag('event', 'whatsapp_click', {
                cta_context: context,
                page_location: window.location.href,
                ...data
            });
        }

        // Meta Pixel
        if (typeof fbq === 'function') {
            fbq('trackCustom', 'WhatsAppClick', {
                cta_context: context,
                ...data
            });
        }

        // Custom event for other integrations
        window.dispatchEvent(new CustomEvent('altiq:whatsapp-click', {
            detail: { context, data }
        }));
    }

    // ──────────────────────────────────────────────────────────────
    // Event Listeners
    // ──────────────────────────────────────────────────────────────

    // Track clicks on WhatsApp links
    document.addEventListener('click', function(e) {
        const link = e.target.closest('a[href*="wa.me"]');
        if (link) {
            const context = link.dataset.ctaContext || 'unknown';
            trackWhatsAppClick(context, link);
        }
    }, true); // Use capture phase to catch before navigation

    // Track middle-click / ctrl-click (new tab)
    document.addEventListener('auxclick', function(e) {
        if (e.button === 1) { // Middle click
            const link = e.target.closest('a[href*="wa.me"]');
            if (link) {
                const context = link.dataset.ctaContext || 'unknown';
                trackWhatsAppClick(context, link);
            }
        }
    }, true);

    // ──────────────────────────────────────────────────────────────
    // Public API
    // ──────────────────────────────────────────────────────────────

    window.altiqWhatsApp = {
        trackClick: trackWhatsAppClick,
        getHistory: function() {
            try {
                return JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
            } catch {
                return [];
            }
        },
        clearHistory: function() {
            localStorage.removeItem(STORAGE_KEY);
        }
    };

    // ──────────────────────────────────────────────────────────────
    // Debug Helper
    // ──────────────────────────────────────────────────────────────

    if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
        console.log('[AltIQ WhatsApp] Tracking initialized');
        window.altiqWhatsApp.debug = function() {
            console.table(window.altiqWhatsApp.getHistory());
        };
    }

})();