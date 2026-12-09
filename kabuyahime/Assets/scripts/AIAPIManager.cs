using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

public class AIAPIManager : MonoBehaviour
{
    [Header("AI API設定")]
    [SerializeField] private string baseUrl =
        "http://127.0.0.1:8001";

    [SerializeField] private int timeoutSeconds = 150;

    // =====================================
    // 投資フィードバック
    // =====================================

    [Serializable]
    public class TradeFeedbackRequest
    {
        public string user_id;
        public string stock_code;
        public string stock_name;
        public string side;
        public int quantity;
        public float price;
        public string traded_at;
    }

    [Serializable]
    public class SellFeedbackRequest : TradeFeedbackRequest
    {
        public double realized_profit_loss;
    }

    [Serializable]
    public class TradeFeedbackResponse
    {
        public string feedback;
        public string character_id;
        public string character_name;
        public int remaining_today;
    }

    public void RequestTradeFeedback(
        string userId,
        string stockCode,
        string stockName,
        string side,
        int quantity,
        float price,
        string tradedAt,
        double realizedProfit,
        Action<string> onSuccess,
        Action<string> onError
    )
    {
        if (side != "buy" && side != "sell")
        {
            onError?.Invoke("売買区分が不正です");
            return;
        }

        string json;

        if (side == "sell")
        {
            SellFeedbackRequest data =
                new SellFeedbackRequest
                {
                    user_id = userId,
                    stock_code = stockCode,
                    stock_name = stockName,
                    side = side,
                    quantity = quantity,
                    price = price,
                    traded_at = tradedAt,
                    realized_profit_loss = realizedProfit
                };

            json = JsonUtility.ToJson(data);
        }
        else
        {
            TradeFeedbackRequest data =
                new TradeFeedbackRequest
                {
                    user_id = userId,
                    stock_code = stockCode,
                    stock_name = stockName,
                    side = side,
                    quantity = quantity,
                    price = price,
                    traded_at = tradedAt
                };

            json = JsonUtility.ToJson(data);
        }

        StartCoroutine(
            PostJson(
                "/api/trade-feedback",
                json,
                response =>
                {
                    TradeFeedbackResponse result =
                        JsonUtility.FromJson
                        <TradeFeedbackResponse>(response);

                    if (result == null ||
                        string.IsNullOrWhiteSpace(result.feedback))
                    {
                        onError?.Invoke(
                            "AIフィードバックが空です"
                        );
                        return;
                    }

                    onSuccess?.Invoke(result.feedback);
                },
                onError
            )
        );
    }

    // =====================================
    // AI会話・スーパーチャット
    // =====================================

    [Serializable]
    public class ChatRequest
    {
        public string user_id;
        public string question;
        public string related_stock_code = "";
        public string related_article_id = "";
        public string user_level = "beginner";
    }

    [Serializable]
    public class ChatResponse
    {
        public string answer;
        public string push_id;
        public string character_id;
        public string character_name;
        public int remaining_today;
    }

    public void RequestChat(
        string userId,
        string question,
        Action<string> onSuccess,
        Action<string> onError
    )
    {
        ChatRequest data = new ChatRequest
        {
            user_id = userId,
            question = question
        };

        string json = JsonUtility.ToJson(data);

        StartCoroutine(
            PostJson(
                "/api/chat",
                json,
                response =>
                {
                    ChatResponse result =
                        JsonUtility.FromJson
                        <ChatResponse>(response);

                    if (result == null ||
                        string.IsNullOrWhiteSpace(result.answer))
                    {
                        onError?.Invoke("AIの回答が空です");
                        return;
                    }

                    onSuccess?.Invoke(result.answer);
                },
                onError
            )
        );
    }

    // =====================================
    // 共通HTTP通信処理
    // =====================================

    private IEnumerator PostJson(
        string endpoint,
        string json,
        Action<string> onSuccess,
        Action<string> onError
    )
    {
        string url = baseUrl.TrimEnd('/') + endpoint;

        byte[] body = Encoding.UTF8.GetBytes(json);

        using (UnityWebRequest request =
            new UnityWebRequest(url, "POST"))
        {
            request.uploadHandler =
                new UploadHandlerRaw(body);

            request.downloadHandler =
                new DownloadHandlerBuffer();

            request.SetRequestHeader(
                "Content-Type",
                "application/json"
            );

            request.timeout = timeoutSeconds;

            Debug.Log("【AI通信開始】" + url);

            float startTime = Time.realtimeSinceStartup;

            yield return request.SendWebRequest();

            float elapsed =
                Time.realtimeSinceStartup - startTime;

            if (request.result ==
                UnityWebRequest.Result.Success)
            {
                Debug.Log(
                    $"【AI通信成功】{elapsed:F2}秒"
                );

                try
                {
                    onSuccess?.Invoke(
                        request.downloadHandler.text
                    );
                }
                catch (Exception e)
                {
                    Debug.LogError(
                        "【AI回答処理失敗】" + e.Message
                    );

                    onError?.Invoke(e.Message);
                }
            }
            else
            {
                string error =
                    $"HTTP {request.responseCode} : " +
                    request.error;

                Debug.LogError(
                    "【AI通信失敗】" + error +
                    "\n" + request.downloadHandler.text
                );

                onError?.Invoke(error);
            }
        }
    }
}