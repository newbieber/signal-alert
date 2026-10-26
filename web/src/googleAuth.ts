type CodeResponse = {
  code?: string;
  error?: string;
};

type GoogleCodeClient = {
  requestCode: () => void;
};

type GoogleNamespace = {
  accounts: {
    oauth2: {
      initCodeClient: (config: {
        client_id: string;
        scope: string;
        ux_mode: "popup";
        callback: (response: CodeResponse) => void;
      }) => GoogleCodeClient;
    };
  };
};

declare global {
  interface Window {
    google?: GoogleNamespace;
  }
}

export const webRedirectUri = "postmessage";

let loading: Promise<void> | null = null;

function loadGoogleScript(): Promise<void> {
  if (window.google?.accounts.oauth2) {
    return Promise.resolve();
  }
  if (loading) {
    return loading;
  }
  loading = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => {
      loading = null;
      reject(new Error("구글 로그인 스크립트를 불러오지 못했습니다."));
    };
    document.head.appendChild(script);
  });
  return loading;
}

export async function requestGoogleCode(clientId: string): Promise<string> {
  await loadGoogleScript();
  const google = window.google;
  if (!google) {
    throw new Error("구글 로그인 스크립트를 불러오지 못했습니다.");
  }
  return new Promise((resolve, reject) => {
    const client = google.accounts.oauth2.initCodeClient({
      client_id: clientId,
      scope: "openid email",
      ux_mode: "popup",
      callback: (response) => {
        if (response.code) {
          resolve(response.code);
          return;
        }
        reject(new Error("구글 로그인을 취소했습니다."));
      },
    });
    client.requestCode();
  });
}
