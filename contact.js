const FORM_ENDPOINT = 'https://formspree.io/f/xrbnryqa'; // updated with provided Formspree endpoint
        const CONTACT_EMAIL = 'vani242005@gmail.com'; // email to receive fallback mailto messages

        (function() {
            const contactForm = document.getElementById('contactForm');
            const statusEl = document.getElementById('contactStatus');
            if (!contactForm) return;

            function showStatus(msg, color) {
                if (!statusEl) return;
                statusEl.style.display = 'block';
                statusEl.style.color = color || 'var(--cyan)';
                statusEl.textContent = msg;
            }

            contactForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                if (statusEl) { statusEl.style.display = 'none'; }

                const name = document.getElementById('cf-name').value.trim();
                const email = document.getElementById('cf-email').value.trim();
                const subject = document.getElementById('cf-subject').value.trim();
                const message = document.getElementById('cf-message').value.trim();

                if (!name || !email || !message) {
                    showStatus('Please fill in name, email and message.', 'crimson');
                    return;
                }

                // If a FORM_ENDPOINT is configured, POST JSON to it (Formspree-style)
                if (FORM_ENDPOINT) {
                    try {
                        showStatus('Sending...');
                        const res = await fetch(FORM_ENDPOINT, {
                            method: 'POST',
                            headers: { 'Accept': 'application/json', 'Content-Type': 'application/json' },
                            body: JSON.stringify({ name, email, subject, message })
                        });

                        if (res.ok) {
                            showStatus('Thanks — your message was sent.', 'lightgreen');
                            contactForm.reset();
                        } else {
                            const data = await res.json().catch(() => null);
                            showStatus((data && data.error) ? data.error : 'Submission failed — please try again.', 'crimson');
                        }
                    } catch (err) {
                        console.error('Form submission error', err);
                        showStatus('Error sending message. Please try again later.', 'crimson');
                    }

                    return;
                }

                // Fallback: open user's email client with prefilled content (mailto)
                const mailtoSubject = subject || 'Website Contact';
                const body = `Name: ${name}\nEmail: ${email}\n\n${message}`;
                window.location.href = `mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent(mailtoSubject)}&body=${encodeURIComponent(body)}`;
            });
        })();
