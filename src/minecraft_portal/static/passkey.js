// The passkey pages' script (LOCAL_ACCOUNTS=1): WebAuthn has no HTML form of its own, so this runs
// the ceremony the page's form describes (data-passkey: "register" on an invite's page, "sign-in"
// on the sign-in page; the challenge, the RP ID and, for a registration, the site's name, the
// account's user handle and name), puts the authenticator's answer into the form's hidden fields
// (base64url) and posts the form. The server checks everything; nothing here is trusted.
"use strict";
(() => {
  const form = document.querySelector("form[data-passkey]");
  if (!form) {
    return;
  }
  const start = form.querySelector("[data-passkey-start]");
  const problem = form.querySelector("[data-passkey-error]");
  if (!window.PublicKeyCredential || !navigator.credentials) {
    problem.hidden = false;
    return;
  }
  const bytes = (text) => {
    const plain = text.replace(/-/g, "+").replace(/_/g, "/");
    const padded = plain + "=".repeat((4 - (plain.length % 4)) % 4);
    return Uint8Array.from(atob(padded), (char) => char.charCodeAt(0));
  };
  const encoded = (buffer) => {
    let binary = "";
    for (const byte of new Uint8Array(buffer)) {
      binary += String.fromCharCode(byte);
    }
    return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  };
  const set = (name, buffer) => {
    form.elements.namedItem(name).value = buffer ? encoded(buffer) : "";
  };
  const data = form.dataset;
  // Within the ceremony's cookie (five minutes).
  const timeout = 240000;
  start.hidden = false;
  start.addEventListener("click", async () => {
    start.disabled = true;
    problem.hidden = true;
    try {
      if (data.passkey === "register") {
        const made = await navigator.credentials.create({
          publicKey: {
            challenge: bytes(data.challenge),
            rp: { id: data.rpId, name: data.rpName },
            user: { id: bytes(data.userId), name: data.userName, displayName: data.userName },
            pubKeyCredParams: [
              { type: "public-key", alg: -7 },
              { type: "public-key", alg: -257 },
            ],
            authenticatorSelection: { residentKey: "required", requireResidentKey: true, userVerification: "required" },
            attestation: "none",
            timeout,
          },
        });
        set("credential", made.rawId);
        set("client_data", made.response.clientDataJSON);
        set("attestation", made.response.attestationObject);
      } else {
        const used = await navigator.credentials.get({
          publicKey: { challenge: bytes(data.challenge), rpId: data.rpId, userVerification: "required", timeout },
        });
        set("credential", used.rawId);
        set("client_data", used.response.clientDataJSON);
        set("authenticator_data", used.response.authenticatorData);
        set("signature", used.response.signature);
        set("user_handle", used.response.userHandle);
      }
      form.submit();
    } catch {
      problem.hidden = false;
      start.disabled = false;
    }
  });
})();
