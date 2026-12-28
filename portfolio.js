const themeButton = document.querySelector("#themeToggle");
const page = document.documentElement;

function applyTheme(theme) {
    const light = theme === "light";
    page.dataset.theme = theme;
    themeButton.textContent = light ? "☾" : "☀";
    themeButton.setAttribute("aria-label", light ? "Switch to dark theme" : "Switch to light theme");
}

let savedTheme;
try {
    savedTheme = localStorage.getItem("theme");
} catch {
    savedTheme = null;
}
applyTheme(savedTheme === "light" ? "light" : "dark");

themeButton.addEventListener("click", () => {
    const theme = page.dataset.theme === "light" ? "dark" : "light";
    applyTheme(theme);
    try {
        localStorage.setItem("theme", theme);
    } catch {
        // The current page can still use the selected theme.
    }
});

const scene = document.querySelector(".portrait-scene");
const motionAllowed = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
scene.addEventListener("pointermove", (event) => {
    if (!motionAllowed.matches) return;
    const bounds = scene.getBoundingClientRect();
    const horizontal = (event.clientX - bounds.left) / bounds.width - 0.5;
    const vertical = (event.clientY - bounds.top) / bounds.height - 0.5;
    scene.style.setProperty("--tilt-x", `${vertical * -13}deg`);
    scene.style.setProperty("--tilt-y", `${horizontal * 15}deg`);
});
scene.addEventListener("pointerleave", () => {
    scene.style.removeProperty("--tilt-x");
    scene.style.removeProperty("--tilt-y");
});
