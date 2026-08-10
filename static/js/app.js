/**
 * Client-side enhancements for Anne Seow's Recipe Book.
 * Search debouncing and original image lightbox.
 */

(function () {
    "use strict";

    // --- Live search (debounced, updates URL without full reload feel) ---
    const searchForm = document.getElementById("search-form");
    const searchInput = document.getElementById("search-input");
    const categoryFilter = document.getElementById("category-filter");
    const resultsContainer = document.getElementById("recipe-results");

    if (searchForm && searchInput && resultsContainer) {
        let debounceTimer = null;

        function submitSearch() {
            const params = new URLSearchParams();
            const q = searchInput.value.trim();
            const category = categoryFilter ? categoryFilter.value : "All";

            if (q) params.set("q", q);
            if (category && category !== "All") params.set("category", category);

            const queryString = params.toString();
            const url = queryString ? `${searchForm.action}?${queryString}` : searchForm.action;

            // Update browser history without reload
            history.replaceState(null, "", url);

            fetch(`/api/recipes?${params.toString()}`)
                .then((response) => response.json())
                .then((recipes) => renderResults(recipes))
                .catch(() => {
                    // Fall back to normal form submit on error
                    searchForm.submit();
                });
        }

        function renderResults(recipes) {
            if (recipes.length === 0) {
                resultsContainer.innerHTML = `
                    <div class="empty-state">
                        <p>No recipes match your search. Try different words or clear the filters.</p>
                        <a href="/recipes/add" class="btn btn-primary">Add Recipe</a>
                    </div>`;
                return;
            }

            const countLabel = `${recipes.length} recipe${recipes.length !== 1 ? "s" : ""} found`;
            const cards = recipes
                .map((recipe) => {
                    const desc = recipe.description || "";
                    const shortDesc =
                        desc.length > 120 ? `${escapeHtml(desc.slice(0, 120))}…` : escapeHtml(desc);
                    const imageBlock = recipe.original_image_filename
                        ? `<div class="recipe-card-image">
                               <img src="/recipes/${recipe.id}/image"
                                    alt="Photo of ${escapeHtml(recipe.name)}" loading="lazy">
                           </div>`
                        : `<div class="recipe-card-image recipe-card-image--placeholder"><span>No photo</span></div>`;

                    return `
                        <article class="recipe-card">
                            <a href="/recipes/${recipe.id}" class="recipe-card-link">
                                ${imageBlock}
                                <div class="recipe-card-body">
                                    <span class="recipe-card-category">${escapeHtml(recipe.category)}</span>
                                    <h2 class="recipe-card-title">${escapeHtml(recipe.name)}</h2>
                                    ${desc ? `<p class="recipe-card-desc">${shortDesc}</p>` : ""}
                                    <span class="recipe-card-cta">View recipe →</span>
                                </div>
                            </a>
                        </article>`;
                })
                .join("");

            resultsContainer.innerHTML = `
                <p class="results-count">${countLabel}</p>
                <div class="recipe-grid">${cards}</div>`;
        }

        function escapeHtml(text) {
            const div = document.createElement("div");
            div.textContent = text;
            return div.innerHTML;
        }

        searchInput.addEventListener("input", () => {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(submitSearch, 300);
        });

        if (categoryFilter) {
            categoryFilter.addEventListener("change", submitSearch);
        }

        // Prevent default full submit — use API instead
        searchForm.addEventListener("submit", (event) => {
            event.preventDefault();
            submitSearch();
        });
    }

    // --- Original recipe image lightbox ---
    const openBtn = document.getElementById("open-image-modal");
    const modal = document.getElementById("image-modal");
    const closeBtn = document.getElementById("close-image-modal");
    const backdrop = document.getElementById("image-modal-backdrop");

    function openModal() {
        if (!modal) return;
        modal.hidden = false;
        modal.setAttribute("aria-hidden", "false");
        document.body.style.overflow = "hidden";
        closeBtn?.focus();
    }

    function closeModal() {
        if (!modal) return;
        modal.hidden = true;
        modal.setAttribute("aria-hidden", "true");
        document.body.style.overflow = "";
        openBtn?.focus();
    }

    openBtn?.addEventListener("click", openModal);
    closeBtn?.addEventListener("click", closeModal);
    backdrop?.addEventListener("click", closeModal);

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && modal && !modal.hidden) {
            closeModal();
        }
    });
})();
