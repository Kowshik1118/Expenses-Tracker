(function () {

    const savedTheme =
        localStorage.getItem("expenseTheme") || "neon";

    document.documentElement.setAttribute(
        "data-theme",
        savedTheme
    );

    window.setExpenseTheme = function (theme) {

        localStorage.setItem(
            "expenseTheme",
            theme
        );

        document.documentElement.setAttribute(
            "data-theme",
            theme
        );

        updateThemeButtons();
    };

    function updateThemeButtons() {

        const currentTheme =
            document.documentElement.getAttribute("data-theme") || "neon";

        document
            .querySelectorAll("[data-theme-btn]")
            .forEach(function (button) {

                button.classList.toggle(
                    "active",
                    button.dataset.themeBtn === currentTheme
                );

            });
    }

    document.addEventListener(
        "DOMContentLoaded",
        updateThemeButtons
    );

})();