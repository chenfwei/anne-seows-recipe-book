/**
 * Scan Recipe page — image preview and upload status messages.
 */
(function () {
    "use strict";

    const form = document.getElementById("scan-form");
    const fileInput = document.getElementById("scan_image");
    const preview = document.getElementById("scan-preview");
    const previewImg = document.getElementById("scan-preview-img");
    const statusBox = document.getElementById("scan-status");
    const statusText = document.getElementById("scan-status-text");
    const submitBtn = document.getElementById("scan-submit");

    const MAX_BYTES = 10 * 1024 * 1024;
    const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];

    if (!form || !fileInput) return;

    fileInput.addEventListener("change", () => {
        const file = fileInput.files && fileInput.files[0];
        if (!file) {
            preview.hidden = true;
            return;
        }

        if (!ALLOWED_TYPES.includes(file.type)) {
            alert("Please choose a JPG, PNG, or WEBP image.");
            fileInput.value = "";
            preview.hidden = true;
            return;
        }

        if (file.size > MAX_BYTES) {
            alert("Image must be 10 MB or smaller.");
            fileInput.value = "";
            preview.hidden = true;
            return;
        }

        const reader = new FileReader();
        reader.onload = (event) => {
            previewImg.src = event.target.result;
            preview.hidden = false;
        };
        reader.readAsDataURL(file);
    });

    form.addEventListener("submit", () => {
        if (!fileInput.files || !fileInput.files[0]) {
            return;
        }

        submitBtn.disabled = true;
        submitBtn.textContent = "Scanning…";
        statusBox.hidden = false;

        const messages = [
            "Uploading…",
            "Processing image…",
            "Extracting text…",
        ];
        let step = 0;
        statusText.textContent = messages[0];

        const interval = setInterval(() => {
            step += 1;
            if (step < messages.length) {
                statusText.textContent = messages[step];
            } else {
                clearInterval(interval);
            }
        }, 2500);
    });
})();
