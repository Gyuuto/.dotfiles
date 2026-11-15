;; -*- lexical-binding: t; -*-

(use-package agent-shell
  :ensure t
  :config

  (require 'agent-shell-openai)
  (require 'json)

  (setq agent-shell-openai-authentication
        (agent-shell-openai-make-authentication :login t))

  (defun my/codex-start (provider model)
    "PROVIDER と MODEL を指定して新しい Codex セッションを起動する。"
    (setq agent-shell-openai-codex-environment
          (agent-shell-make-environment-variables
           :inherit-env t
           "MODEL_PROVIDER" provider
           "CODEX_CONFIG"
           (json-encode
            `((model_provider . ,provider)
              (model . ,model)))))
    (agent-shell-openai-start-codex))

  (defun agent-shell-codex-openai ()
    (interactive)
    (my/codex-start "openai" "gpt-6-sol"))

  (defun agent-shell-codex-local ()
    (interactive)
    (my/codex-start "strata" "strata"))
  )
