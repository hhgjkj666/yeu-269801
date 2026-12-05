/* GameHub 前端交互
   1. 深浅色主题   2. 吸顶头部   3. 排序切换   4. 游玩计数
   5. 网页试玩     6. 截图放大   7. 快捷键 */
(function () {
  "use strict";

  var doc = document;
  var root = doc.documentElement;

  /* ------------------------------------------------------------ 主题 */
  function applyTheme(theme) {
    root.dataset.theme = theme;
    try { localStorage.setItem("gamehub-theme", theme); } catch (e) {}
    var meta = doc.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "light" ? "#f4f6fb" : "#0b1020");
  }

  var toggle = doc.querySelector(".theme-toggle");
  if (toggle) {
    toggle.addEventListener("click", function () {
      applyTheme(root.dataset.theme === "light" ? "dark" : "light");
    });
  }

  /* ------------------------------------------------------------ 头部吸顶 */
  var header = doc.getElementById("siteHeader");
  if (header) {
    var onScroll = function () {
      header.classList.toggle("is-stuck", window.scrollY > 8);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* ------------------------------------------------------------ 排序 */
  var sortSelect = doc.getElementById("sortSelect");
  if (sortSelect) {
    sortSelect.addEventListener("change", function () {
      var url = new URL(window.location.href);
      url.searchParams.set("sort", sortSelect.value);
      url.searchParams.delete("page");
      url.hash = "games";
      window.location.href = url.toString();
    });
  }

  /* ------------------------------------------------------------ 搜索快捷键 */
  var searchInput = doc.querySelector(".search input");
  doc.addEventListener("keydown", function (event) {
    if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey) return;
    var tag = (event.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;
    if (!searchInput) return;
    event.preventDefault();
    searchInput.focus();
    searchInput.select();
  });

  /* ------------------------------------------------------------ 游玩计数 */
  function csrfToken() {
    var match = doc.cookie.match(/(^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[2]) : "";
  }

  function recordPlay(url) {
    if (!url || !window.fetch) return;
    try {
      fetch(url, {
        method: "POST",
        keepalive: true,
        headers: {
          "X-CSRFToken": csrfToken(),
          "X-Requested-With": "XMLHttpRequest",
          "Accept": "application/json"
        }
      }).catch(function () { /* 计数失败不影响玩家 */ });
    } catch (e) { /* ignore */ }
  }

  doc.querySelectorAll("[data-play-url]").forEach(function (el) {
    el.addEventListener("click", function () {
      recordPlay(el.getAttribute("data-play-url"));
    });
  });

  /* ------------------------------------------------------------ 点赞 */
  var likeBtn = doc.getElementById("likeBtn");
  if (likeBtn) {
    var likeCount = doc.getElementById("likeCount");
    var likeLabel = likeBtn.querySelector(".like-btn__label");
    var likeBusy = false;

    // 计数可能带「1.2k」这种缩写，点完要按真实数字重画，别在缩写上加一
    var rawLikes = parseInt(likeBtn.getAttribute("data-likes-raw") || "0", 10) || 0;
    if (likeCount && /^\d+$/.test(likeCount.textContent.trim())) {
      rawLikes = parseInt(likeCount.textContent.trim(), 10) || rawLikes;
    }

    var paintLike = function (liked, likes) {
      likeBtn.classList.toggle("is-liked", liked);
      likeBtn.setAttribute("aria-pressed", liked ? "true" : "false");
      if (likeLabel) likeLabel.textContent = liked ? "已点赞" : "点赞";
      var shown = likes >= 1000 ? (likes / 1000).toFixed(1) + "k" : String(likes);
      if (likeCount) likeCount.textContent = shown;
      // 「人气」那一行也跟着变，不然点完上面 1、下面还是 0
      var metaLikes = doc.getElementById("metaLikes");
      if (metaLikes) metaLikes.textContent = shown;
    };

    likeBtn.addEventListener("click", function () {
      if (likeBusy) return;
      likeBusy = true;
      var wanted = likeBtn.getAttribute("data-liked") === "1" ? false : true;

      fetch(likeBtn.getAttribute("data-like-url"), {
        method: "POST",
        headers: {
          "X-CSRFToken": csrfToken(),
          "X-Requested-With": "XMLHttpRequest",
          "Accept": "application/json"
        }
      })
        .then(function (res) { return res.ok ? res.json() : Promise.reject(res); })
        .then(function (data) {
          rawLikes = data.likes;
          likeBtn.setAttribute("data-liked", data.liked ? "1" : "0");
          paintLike(data.liked, data.likes);
          if (data.liked) {
            likeBtn.classList.add("is-pop");
            window.setTimeout(function () { likeBtn.classList.remove("is-pop"); }, 480);
          }
        })
        .catch(function () {
          // 网络抖动就按原状态画回去，别让按钮卡在中间态
          paintLike(wanted !== false, rawLikes);
        })
        .finally(function () { likeBusy = false; });
    });
  }

  /* ------------------------------------------------------------ 网页试玩 */
  var webPlayBtn = doc.getElementById("webPlayBtn");
  var playerSection = doc.getElementById("webPlayer");
  var playerFrame = doc.getElementById("webPlayerFrame");

  if (webPlayBtn && playerSection && playerFrame) {
    webPlayBtn.addEventListener("click", function () {
      var src = webPlayBtn.getAttribute("data-frame-src");
      if (!src) return;
      if (!playerFrame.querySelector("iframe")) {
        var iframe = doc.createElement("iframe");
        iframe.src = src;
        iframe.loading = "lazy";
        iframe.allow = "autoplay; fullscreen; gamepad; microphone";
        iframe.setAttribute("title", "网页试玩");
        playerFrame.appendChild(iframe);
      }
      playerSection.hidden = false;
      playerSection.scrollIntoView({ behavior: "smooth", block: "start" });
    });

    var closeBtn = doc.getElementById("webPlayClose");
    if (closeBtn) {
      closeBtn.addEventListener("click", function () {
        playerFrame.innerHTML = "";
        playerSection.hidden = true;
      });
    }
  }

  /* ------------------------------------------------------------ 截图放大 */
  var lightbox = doc.getElementById("lightbox");
  if (lightbox) {
    var lightboxImg = lightbox.querySelector("img");

    doc.querySelectorAll(".shot").forEach(function (btn) {
      btn.addEventListener("click", function () {
        lightboxImg.src = btn.getAttribute("data-full");
        lightbox.hidden = false;
        doc.body.style.overflow = "hidden";
      });
    });

    var closeLightbox = function () {
      lightbox.hidden = true;
      lightboxImg.src = "";
      doc.body.style.overflow = "";
    };

    lightbox.addEventListener("click", function (event) {
      if (event.target === lightbox || event.target.classList.contains("lightbox__close")) {
        closeLightbox();
      }
    });

    doc.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !lightbox.hidden) closeLightbox();
    });
  }
})();
