/**
 * AltIQ - Main JavaScript
 * HTMX event helpers, form UX, analytics
 */

(function() {
    'use strict';

    // ──────────────────────────────────────────────────────────────
    // HTMX Event Handlers
    // ──────────────────────────────────────────────────────────────

    // Show loading state on form submit
    document.body.addEventListener('htmx:beforeRequest', function(evt) {
        const target = evt.detail.target;
        if (target && target.matches('form')) {
            const submitBtn = target.querySelector('button[type="submit"]');
            const spinner = target.querySelector('[id$="-spinner"]');

            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.classList.add('opacity-75', 'cursor-wait');
            }
            if (spinner) {
                spinner.classList.remove('hidden');
            }
        }
    });

    // Reset form state after request
    document.body.addEventListener('htmx:afterRequest', function(evt) {
        const target = evt.detail.target;
        if (target && target.matches('form')) {
            const submitBtn = target.querySelector('button[type="submit"]');
            const spinner = target.querySelector('[id$="-spinner"]');

            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.classList.remove('opacity-75', 'cursor-wait');
            }
            if (spinner) {
                spinner.classList.add('hidden');
            }
        }
    });

    // Handle successful form submission
    document.body.addEventListener('htmx:afterSwap', function(evt) {
        const target = evt.detail.target;
        if (target && target.id === 'form-result') {
            // Scroll to result
            target.scrollIntoView({ behavior: 'smooth', block: 'center' });

            // Track conversion event
            trackEvent('lead_submitted', {
                form_id: 'diagnostico-form',
                timestamp: new Date().toISOString()
            });
        }
    });

    // Handle form validation errors
    document.body.addEventListener('htmx:responseError', function(evt) {
        const target = evt.detail.target;
        if (target && target.matches('form')) {
            trackEvent('form_error', {
                form_id: target.id || 'unknown',
                status: evt.detail.xhr.status,
                timestamp: new Date().toISOString()
            });
        }
    });

    // ──────────────────────────────────────────────────────────────
    // WhatsApp Click Tracking
    // ──────────────────────────────────────────────────────────────

    document.body.addEventListener('click', function(evt) {
        const link = evt.target.closest('a[data-cta-context]');
        if (link && link.href.includes('wa.me')) {
            const context = link.dataset.ctaContext;
            trackEvent('whatsapp_click', {
                cta_context: context,
                href: link.href,
                timestamp: new Date().toISOString()
            });

            // Add visual feedback
            link.classList.add('ring-2', 'ring-green-300');
            setTimeout(() => link.classList.remove('ring-2', 'ring-green-300'), 1000);
        }
    });

    // ──────────────────────────────────────────────────────────────
    // Form Enhancements
    // ──────────────────────────────────────────────────────────────

    // Auto-format phone input
    const phoneInput = document.getElementById('whatsapp_phone');
    if (phoneInput) {
        phoneInput.addEventListener('input', function(e) {
            // Allow only digits, spaces, dashes, parentheses, plus
            let value = e.target.value.replace(/[^\d\s\-\+\(\)]/g, '');

            // Limit length
            if (value.length > 15) {
                value = value.slice(0, 15);
            }

            e.target.value = value;
        });

        // Validate on blur
        phoneInput.addEventListener('blur', function(e) {
            const digits = e.target.value.replace(/\D/g, '');
            if (digits.length > 0 && digits.length !== 10) {
                e.target.setCustomValidity('El teléfono debe tener 10 dígitos (LADA + número)');
                e.target.reportValidity();
            } else {
                e.target.setCustomValidity('');
            }
        });
    }

    // Real-time validation feedback
    const form = document.getElementById('diagnostico-form');
    if (form) {
        const inputs = form.querySelectorAll('input[required], select[required]');

        inputs.forEach(input => {
            input.addEventListener('blur', function() {
                validateField(this);
            });

            input.addEventListener('input', function() {
                if (this.classList.contains('border-red-300')) {
                    validateField(this);
                }
            });
        });
    }

    function validateField(field) {
        const isValid = field.checkValidity();
        if (isValid) {
            field.classList.remove('border-red-300', 'focus:ring-red-500', 'focus:border-red-500');
            field.classList.add('border-green-300', 'focus:ring-green-500', 'focus:border-green-500');
        } else {
            field.classList.remove('border-green-300', 'focus:ring-green-500', 'focus:border-green-500');
            field.classList.add('border-red-300', 'focus:ring-red-500', 'focus:border-red-500');
        }
    }

    // ──────────────────────────────────────────────────────────────
    // UTM Parameter Capture
    // ──────────────────────────────────────────────────────────────

    function captureUTMParams() {
        const params = new URLSearchParams(window.location.search);
        const utmFields = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content'];

        utmFields.forEach(field => {
            const input = document.getElementById(field);
            if (input && params.has(field)) {
                input.value = params.get(field);
            }
        });

        // Store in sessionStorage for persistence across pages
        const utmData = {};
        utmFields.forEach(field => {
            if (params.has(field)) {
                utmData[field] = params.get(field);
            }
        });

        if (Object.keys(utmData).length > 0) {
            sessionStorage.setItem('altiq_utm', JSON.stringify(utmData));
        }
    }

    // Restore UTM from sessionStorage if not in URL
    function restoreUTMParams() {
        const stored = sessionStorage.getItem('altiq_utm');
        if (stored) {
            try {
                const utmData = JSON.parse(stored);
                Object.entries(utmData).forEach(([field, value]) => {
                    const input = document.getElementById(field);
                    if (input && !input.value) {
                        input.value = value;
                    }
                });
            } catch (e) {
                console.warn('Failed to parse stored UTM params:', e);
            }
        }
    }

    // Run on DOM ready
    document.addEventListener('DOMContentLoaded', function() {
        captureUTMParams();
        restoreUTMParams();
    });

    // ──────────────────────────────────────────────────────────────
    // Smooth Scroll for Anchor Links
    // ──────────────────────────────────────────────────────────────

    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function(e) {
            const targetId = this.getAttribute('href');
            if (targetId === '#') return;

            const target = document.querySelector(targetId);
            if (target) {
                e.preventDefault();
                target.scrollIntoView({ behavior: 'smooth', block: 'start' });

                // Update URL without scroll
                history.pushState(null, '', targetId);
            }
        });
    });

    // ──────────────────────────────────────────────────────────────
    // Intersection Observer for Animations
    // ──────────────────────────────────────────────────────────────

    const observerOptions = {
        root: null,
        rootMargin: '0px 0px -50px 0px',
        threshold: 0.1
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate-slide-up');
                observer.unobserve(entry.target);
            }
        });
    }, observerOptions);

    document.addEventListener('DOMContentLoaded', function() {
        document.querySelectorAll('.card, section > div > div').forEach(el => {
            observer.observe(el);
        });
    });

    // ──────────────────────────────────────────────────────────────
    // Analytics / Event Tracking
    // ──────────────────────────────────────────────────────────────

    function trackEvent(eventName, data) {
        // Console log for development
        if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
            console.log(`[AltIQ Analytics] ${eventName}`, data);
        }

        // Send to analytics endpoint (if configured)
        if (window.altiqAnalyticsEndpoint) {
            fetch(window.altiqAnalyticsEndpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ event: eventName, data, timestamp: Date.now() }),
                keepalive: true
            }).catch(() => {}); // Silently fail
        }

        // Google Analytics 4 (if gtag is available)
        if (typeof gtag === 'function') {
            gtag('event', eventName, data);
        }

        // Meta Pixel (if fbq is available)
        if (typeof fbq === 'function') {
            fbq('trackCustom', eventName, data);
        }
    }

    // Expose trackEvent globally for inline handlers
    window.altiqTrackEvent = trackEvent;

    // ──────────────────────────────────────────────────────────────
    // Mobile Menu Toggle
    // ──────────────────────────────────────────────────────────────

    document.addEventListener('DOMContentLoaded', function() {
        const menuBtn = document.querySelector('[aria-controls="mobile-menu"]');
        const mobileMenu = document.getElementById('mobile-menu');

        if (menuBtn && mobileMenu) {
            menuBtn.addEventListener('click', function() {
                const isExpanded = this.getAttribute('aria-expanded') === 'true';
                this.setAttribute('aria-expanded', !isExpanded);
                mobileMenu.classList.toggle('hidden');
            });

            // Close menu when clicking a link
            mobileMenu.querySelectorAll('a').forEach(link => {
                link.addEventListener('click', () => {
                    mobileMenu.classList.add('hidden');
                    menuBtn.setAttribute('aria-expanded', 'false');
                });
            });
        }
    });

    // ──────────────────────────────────────────────────────────────
    // Performance: Preload WhatsApp on hover
    // ──────────────────────────────────────────────────────────────

    let waPreloaded = false;
    document.body.addEventListener('mouseover', function(e) {
        if (!waPreloaded && e.target.closest('a[data-cta-context]')) {
            // Preconnect to wa.me
            const link = document.createElement('link');
            link.rel = 'preconnect';
            link.href = 'https://wa.me';
            link.crossOrigin = 'anonymous';
            document.head.appendChild(link);
            waPreloaded = true;
        }
    }, { once: true, passive: true });

})();