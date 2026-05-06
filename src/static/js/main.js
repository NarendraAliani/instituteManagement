document.addEventListener('DOMContentLoaded', () => {
    // Theme toggle logic
    const themeSwitch = document.getElementById('themeSwitch');
    const html = document.documentElement;
    const themeIcon = themeSwitch.querySelector('i');

    const currentTheme = localStorage.getItem('theme') || 'light';
    html.setAttribute('data-theme', currentTheme);
    updateThemeIcon(currentTheme);

    themeSwitch.addEventListener('click', () => {
        let theme = html.getAttribute('data-theme');
        let newTheme = theme === 'dark' ? 'light' : 'dark';
        
        html.setAttribute('data-theme', newTheme);
        localStorage.setItem('theme', newTheme);
        updateThemeIcon(newTheme);
    });

    function updateThemeIcon(theme) {
        if (theme === 'dark') {
            themeIcon.className = 'fas fa-sun';
        } else {
            themeIcon.className = 'fas fa-moon';
        }
    }

    // Sidebar toggle logic
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebar = document.getElementById('sidebar');
    
    // Create an overlay element for mobile
    const overlay = document.createElement('div');
    overlay.className = 'sidebar-overlay';
    document.body.appendChild(overlay);
    
    sidebarToggle.addEventListener('click', () => {
        if (window.innerWidth < 992) {
            sidebar.classList.toggle('mobile-open');
            overlay.classList.toggle('show');
            document.body.classList.toggle('overflow-hidden'); // Prevent background scroll
        } else {
            sidebar.classList.toggle('collapsed');
        }
    });

    // Close sidebar on mobile when clicking outside (on the overlay)
    overlay.addEventListener('click', () => {
        if (window.innerWidth < 992) {
            sidebar.classList.remove('mobile-open');
            overlay.classList.remove('show');
            document.body.classList.remove('overflow-hidden');
        }
    });
    
    // Auto-adjust layout on resize
    window.addEventListener('resize', () => {
        if (window.innerWidth >= 992) {
            sidebar.classList.remove('mobile-open');
            overlay.classList.remove('show');
            document.body.classList.remove('overflow-hidden');
        }
    });
});
