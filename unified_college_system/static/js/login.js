// static/js/login.js
document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("loginForm");
    const msg = document.getElementById("message");
    const btn = document.getElementById("submitBtn");

    if (!form) return;

    form.addEventListener("submit", async function (e) {
        e.preventDefault();

        // UI Feedback
        msg.textContent = "";
        msg.className = "small mt-2"; // Reset classes
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Signing in...';

        // 1. Collect all 3 fields (Multi-College Support)
        const collegeName = document.getElementsByName("college_name")[0].value || "";
        const username = document.getElementsByName("username")[0].value || "";
        const password = document.getElementsByName("password")[0].value || "";

        // 2. Build form body
        const formBody = new URLSearchParams();
        formBody.append("college_name", collegeName);
        formBody.append("username", username);
        formBody.append("password", password);

        try {
            // 3. Hit our unified auth route
            const resp = await fetch("/auth/login", {
                method: "POST",
                credentials: "include", // Essential for session cookies
                headers: { "Content-Type": "application/x-www-form-urlencoded" },
                body: formBody.toString()
            });

            // 4. Handle response
            if (resp.ok || resp.redirected) {
                msg.className = "text-success small mt-2";
                msg.textContent = "Success! Redirecting...";
                // If the server redirected us, follow it, otherwise go to home
                window.location.href = resp.url || "/";
            } else {
                // If 401 or 500, show error
                const errorText = await resp.text();
                msg.className = "text-danger small mt-2";
                msg.textContent = "Invalid credentials or institution not found.";
            }
        } catch (err) {
            console.error("Login error:", err);
            msg.className = "text-danger small mt-2";
            msg.textContent = "Connection error. Please try again.";
        } finally {
            btn.disabled = false;
            btn.textContent = "Login";
        }
    });
});