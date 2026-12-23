;; -*- lexical-binding: t; -*-

(require 'eca)

;; ECA: ストリーミング中の明示的なフォント装飾を抑制
(with-eval-after-load 'eca
  (when (boundp 'eca-chat-fontify-debounce-interval)
    (setq eca-chat-fontify-debounce-interval nil))

  ;; ストリーミング出力をまとめて反映する間隔（秒）
  (when (boundp 'eca-chat-stream-flush-interval)
    (setq eca-chat-stream-flush-interval 0.10)))

;; ECAのチャットバッファだけ、JIT Lockの装飾も遅らせる
(add-hook 'eca-chat-mode-hook
          (lambda ()
            (setq-local jit-lock-defer-time 0.5)
            (setq-local jit-lock-stealth-time nil)))

(with-eval-after-load 'eca-chat
  (set-face-attribute 'eca-chat-option-value-face
                      nil :foreground "#e0e0e0" :weight 'bold))

;; add key binding for completion and rewrite
(global-set-key (kbd "C-c <tab>") 'eca-complete)
(global-set-key (kbd "C-c r") 'eca-rewrite)

;; set default model for .eca/config.json
(setenv "ECA_CHAT_DEFAULT_MODEL" "")
(setenv "ECA_REWRITE_DEFAULT_MODEL" "")
(setenv "ECA_COMPLETION_DEFAULT_MODEL" "")

(defun my/eca-chat-backspace (n)
  "Prevent backward deletion outside the ECA prompt."
  (interactive "p")
  (let ((start (eca-chat--prompt-field-start-point)))
    (when start
      (cond
       ;; 選択範囲が入力欄内に収まっている場合のみ削除
       ((use-region-p)
        (when (>= (region-beginning) start)
          (delete-region (region-beginning) (region-end))))
       ;; 入力欄の先頭を越えない範囲で削除
       ((and (> (point) start) (> n 0))
        (delete-region (max start (- (point) n))
                       (point)))))))

(with-eval-after-load 'eca-chat
  ;; 送信・改行
  (keymap-set eca-chat-mode-map "RET"
              #'eca-chat--key-pressed-newline)
  (keymap-set eca-chat-mode-map "C-<return>"
              #'eca-chat--key-pressed-return)
  (keymap-set eca-chat-mode-map "C-S-<return>"
              #'eca-chat--key-pressed-queue)

  (define-key eca-chat-mode-map
              (kbd "C-^")
              (lookup-key eca-chat-mode-map
                          (kbd "C-<return>")))

  ;; 入力欄の保護
  (keymap-set eca-chat-mode-map "DEL"
              #'my/eca-chat-backspace)
  (keymap-set eca-chat-mode-map "<backspace>"
              #'my/eca-chat-backspace))
