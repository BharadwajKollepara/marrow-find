document.addEventListener("DOMContentLoaded", () => {
    console.log("JavaScript Loaded");

    // Auto-hide flash messages after 3 seconds
    setTimeout(() => {
        let alerts = document.querySelectorAll(".flash-messages");
        alerts.forEach(alert => alert.style.display = "none");
    }, 3000);
});
