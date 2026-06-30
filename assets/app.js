const menuButton = document.querySelector(".menu-button");
const sidebar = document.querySelector(".sidebar");
const navLinks = Array.from(document.querySelectorAll(".sidebar a"));
const sections = navLinks
  .map((link) => document.querySelector(link.getAttribute("href")))
  .filter(Boolean);
const progress = document.querySelector("#reading-progress");
const backToTop = document.querySelector(".back-to-top");
const codeBlocks = Array.from(document.querySelectorAll("pre"));

function closeMenu() {
  sidebar.classList.remove("open");
  menuButton.setAttribute("aria-expanded", "false");
}

menuButton.addEventListener("click", () => {
  const isOpen = sidebar.classList.toggle("open");
  menuButton.setAttribute("aria-expanded", String(isOpen));
});

navLinks.forEach((link) => {
  link.addEventListener("click", closeMenu);
});

function updateActiveLink() {
  const offset = window.scrollY + 120;
  let currentId = sections[0]?.id;

  sections.forEach((section) => {
    if (section.offsetTop <= offset) {
      currentId = section.id;
    }
  });

  navLinks.forEach((link) => {
    link.classList.toggle("active", link.getAttribute("href") === `#${currentId}`);
  });
}

function updateProgress() {
  const scrollTop = window.scrollY;
  const height = document.documentElement.scrollHeight - window.innerHeight;
  const percent = height > 0 ? Math.min(100, (scrollTop / height) * 100) : 0;
  progress.style.width = `${percent}%`;
  backToTop.classList.toggle("visible", scrollTop > 600);
}

window.addEventListener("scroll", () => {
  updateActiveLink();
  updateProgress();
});

window.addEventListener("resize", () => {
  if (window.innerWidth > 980) {
    closeMenu();
  }
});

backToTop.addEventListener("click", () => {
  window.scrollTo({ top: 0, behavior: "smooth" });
});

updateActiveLink();
updateProgress();
