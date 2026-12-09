using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class TradeReflectionManager : MonoBehaviour
{
    [Header("振り返りUI")]
    [SerializeField] private TMP_InputField reflectionInput;
    [SerializeField] private Button saveButton;
    [SerializeField] private TMP_Text statusText;

    [Header("AIフィードバック設定")]
    [SerializeField] private AIAPIManager aiAPIManager;
    [SerializeField] private TMP_Text aiFeedbackText;

    [Header("ユーザー設定")]
    [SerializeField] private string userId = "test_user";

    [Header("JSON設定")]
    [SerializeField] private string fileName = "trade_reviews.json";

    [Serializable]
    private class Review
    {
        public string tradeId;
        public string reflection;
        public string aiFeedback;
        public string updatedAt;
    }

    [Serializable]
    private class ReviewFile
    {
        public List<Review> reviews = new List<Review>();
    }

    [Serializable]
    private class LegacyEntry
    {
        public string tradeId;
        public string text;
    }

    [Serializable]
    private class LegacyFile
    {
        public List<LegacyEntry> entries =
            new List<LegacyEntry>();
    }

    private ReviewFile data = new ReviewFile();
    private LegacyFile legacyData = new LegacyFile();

    private string selectedTradeId;
    private bool loadFailed;
    private bool initialized;

    // AI通信中の取引ID
    private readonly HashSet<string> requestingTrades =
        new HashSet<string>();

    // JSON保存に失敗した場合の一時保持
    private readonly Dictionary<string, string> pendingFeedback =
        new Dictionary<string, string>();

    private string SavePath => Path.Combine(
        Application.streamingAssetsPath,
        fileName
    );

    private string LegacyPath => Path.Combine(
        Application.persistentDataPath,
        "trade_reflections.json"
    );

    // =====================================
    // 初期化
    // =====================================

    private void OnEnable()
    {
        if (!initialized)
        {
            FindUI();
            LoadReviews();
            LoadLegacyReviews();

            if (aiAPIManager == null)
            {
                aiAPIManager =
                    FindFirstObjectByType<AIAPIManager>();
            }

            if (saveButton != null)
                saveButton.interactable = false;

            if (reflectionInput != null)
                reflectionInput.interactable = false;

            SetAIFeedback("取引を選択してください");

            initialized = true;
        }

        if (saveButton != null)
        {
            saveButton.onClick.RemoveListener(
                SaveReflection
            );

            saveButton.onClick.AddListener(
                SaveReflection
            );
        }
    }

    private void OnDisable()
    {
        if (saveButton != null)
        {
            saveButton.onClick.RemoveListener(
                SaveReflection
            );
        }
    }

    private void FindUI()
    {
        if (reflectionInput == null)
        {
            TMP_InputField[] inputs =
                FindObjectsByType<TMP_InputField>(
                    FindObjectsInactive.Include,
                    FindObjectsSortMode.None
                );

            foreach (TMP_InputField input in inputs)
            {
                if (input.name == "ReflectionInputField")
                {
                    reflectionInput = input;
                    break;
                }
            }
        }

        if (saveButton == null)
        {
            Button[] buttons =
                FindObjectsByType<Button>(
                    FindObjectsInactive.Include,
                    FindObjectsSortMode.None
                );

            foreach (Button button in buttons)
            {
                if (button.name == "ReflectionSaveButton")
                {
                    saveButton = button;
                    break;
                }
            }
        }

        if (reflectionInput == null)
        {
            Debug.LogError(
                "【振り返り】ReflectionInputFieldが見つかりません"
            );
        }

        if (saveButton == null)
        {
            Debug.LogError(
                "【振り返り】ReflectionSaveButtonが見つかりません"
            );
        }
    }

    // =====================================
    // JSON読み込み
    // =====================================

    private void LoadReviews()
    {
        if (!File.Exists(SavePath))
        {
            Debug.LogWarning(
                "【振り返り】JSONが見つかりません: " +
                SavePath
            );

            return;
        }

        try
        {
            string json = File.ReadAllText(SavePath);

            ReviewFile loaded =
                JsonUtility.FromJson<ReviewFile>(json);

            if (loaded == null || loaded.reviews == null)
            {
                loadFailed = true;

                Debug.LogError(
                    "【振り返り】JSON形式が不正です"
                );

                return;
            }

            data = loaded;

            Debug.Log(
                "【振り返り読込成功】" + SavePath
            );
        }
        catch (Exception e)
        {
            loadFailed = true;

            Debug.LogError(
                "【振り返り読込失敗】" + e.Message
            );
        }
    }

    private void LoadLegacyReviews()
    {
        if (!File.Exists(LegacyPath))
            return;

        try
        {
            LegacyFile loaded =
                JsonUtility.FromJson<LegacyFile>(
                    File.ReadAllText(LegacyPath)
                );

            if (loaded != null && loaded.entries != null)
            {
                legacyData = loaded;
            }

            Debug.Log(
                "【旧振り返り読込成功】" + LegacyPath
            );
        }
        catch (Exception e)
        {
            Debug.LogWarning(
                "【旧振り返り読込失敗】" + e.Message
            );
        }
    }

    // =====================================
    // 取引選択：8引数版
    // =====================================

    public void SelectTrade(
        string id,
        string ticker,
        string dateTime,
        string type,
        int quantity,
        float price,
        string stockName,
        double realizedProfit
    )
    {
        if (!isActiveAndEnabled)
            return;

        SelectTradeInternal(
            id,
            ticker,
            dateTime,
            type,
            quantity,
            price,
            stockName,
            realizedProfit,
            true
        );
    }

    // =====================================
    // 旧6引数版
    // =====================================

    public void SelectTrade(
        string id,
        string ticker,
        string dateTime,
        string type,
        int quantity,
        float price
    )
    {
        if (!isActiveAndEnabled)
            return;

        SelectTradeInternal(
            id,
            ticker,
            dateTime,
            type,
            quantity,
            price,
            ticker,
            0,
            false
        );
    }

    // =====================================
    // 旧5引数版
    // =====================================

    public void SelectTrade(
        string ticker,
        string dateTime,
        string type,
        int quantity,
        float price
    )
    {
        SelectTrade(
            "",
            ticker,
            dateTime,
            type,
            quantity,
            price
        );
    }

    // =====================================
    // 取引選択共通処理
    // =====================================

    private void SelectTradeInternal(
        string id,
        string ticker,
        string dateTime,
        string type,
        int quantity,
        float price,
        string stockName,
        double realizedProfit,
        bool hasTradeDetails
    )
    {
        string legacyId = MakeLegacyId(
            ticker,
            dateTime,
            type,
            quantity,
            price
        );

        selectedTradeId = string.IsNullOrEmpty(id)
            ? legacyId
            : id;

        Review review = FindReview(selectedTradeId);

        // 旧振り返りデータの引き継ぎ
        if (review == null)
        {
            LegacyEntry oldEntry = legacyData.entries.Find(
                e => e.tradeId == legacyId
            );

            if (oldEntry != null)
            {
                review = new Review
                {
                    tradeId = selectedTradeId,
                    reflection = oldEntry.text,
                    aiFeedback = "",
                    updatedAt = ""
                };

                data.reviews.Add(review);
            }
        }

        // 振り返り表示
        if (reflectionInput != null)
        {
            reflectionInput.interactable = !loadFailed;

            reflectionInput.SetTextWithoutNotify(
                review != null
                    ? review.reflection ?? ""
                    : ""
            );
        }

        if (saveButton != null)
        {
            saveButton.interactable =
                reflectionInput != null && !loadFailed;
        }

        SetStatus(
            loadFailed
                ? "JSONの読み込みに失敗しました"
                : review != null
                    ? "保存済みの振り返りを読み込みました"
                    : "振り返りを入力できます"
        );

        if (loadFailed)
        {
            SetAIFeedback("JSON読込エラー");
            return;
        }

        // 保存済みのAI回答があれば再取得しない
        if (review != null &&
            !string.IsNullOrWhiteSpace(review.aiFeedback))
        {
            SetAIFeedback(review.aiFeedback);

            Debug.Log(
                "【AI】保存済みフィードバックを表示"
            );

            return;
        }

        // 前回保存に失敗した回答があれば再保存
        if (pendingFeedback.TryGetValue(
            selectedTradeId,
            out string pendingAnswer))
        {
            SaveAIFeedback(
                selectedTradeId,
                pendingAnswer
            );

            return;
        }

        // 通信中の取引は再取得しない
        if (requestingTrades.Contains(selectedTradeId))
        {
            SetAIFeedback(
                "AIがフィードバックを生成しています..."
            );

            return;
        }

        if (!hasTradeDetails)
        {
            SetAIFeedback("取引情報が不足しています");
            return;
        }

        // 未取得の場合のみ自動取得
        RequestAIFeedback(
            selectedTradeId,
            ticker,
            stockName,
            type,
            quantity,
            price,
            dateTime,
            realizedProfit
        );
    }

    // =====================================
    // AIフィードバック自動取得
    // =====================================

    private void RequestAIFeedback(
        string tradeId,
        string ticker,
        string stockName,
        string type,
        int quantity,
        float price,
        string dateTime,
        double realizedProfit
    )
    {
        if (aiAPIManager == null)
        {
            SetAIFeedback("AIAPIManagerが未設定です");
            return;
        }

        if (!aiAPIManager.isActiveAndEnabled)
        {
            SetAIFeedback("AIAPIManagerが無効です");
            return;
        }

        if (string.IsNullOrWhiteSpace(userId))
        {
            SetAIFeedback("ユーザーIDが未設定です");
            return;
        }

        if (type != "buy" && type != "sell")
        {
            SetAIFeedback("売買区分が不正です");
            return;
        }

        if (string.IsNullOrWhiteSpace(ticker) ||
            quantity <= 0 || price <= 0)
        {
            SetAIFeedback("取引情報が不正です");
            return;
        }

        // 二重通信防止
        if (!requestingTrades.Add(tradeId))
            return;

        SetAIFeedback(
            "AIがフィードバックを生成しています..."
        );

        string stockCode = ticker;

        // AI API用の銘柄コード
        if (stockCode.EndsWith(
            ".T",
            StringComparison.OrdinalIgnoreCase))
        {
            stockCode = stockCode.Substring(
                0,
                stockCode.Length - 2
            );
        }

        if (string.IsNullOrWhiteSpace(stockName))
            stockName = ticker;

        Debug.Log(
            "【AIフィードバック取得開始】" + tradeId
        );

        aiAPIManager.RequestTradeFeedback(
            userId,
            stockCode,
            stockName,
            type,
            quantity,
            price,
            dateTime,
            realizedProfit,

            // 成功時
            feedback =>
            {
                if (this == null)
                    return;

                requestingTrades.Remove(tradeId);

                SaveAIFeedback(
                    tradeId,
                    feedback
                );
            },

            // 失敗時
            error =>
            {
                if (this == null)
                    return;

                requestingTrades.Remove(tradeId);

                if (selectedTradeId == tradeId)
                {
                    SetAIFeedback(
                        "AI回答の取得に失敗しました。"
                        + "取引を再選択してください。"
                    );
                }

                Debug.LogError(
                    "【AI取得失敗】" + error
                );
            }
        );
    }

    // =====================================
    // AIフィードバック保存
    // =====================================

    private void SaveAIFeedback(
        string tradeId,
        string feedback
    )
    {
        if (string.IsNullOrWhiteSpace(feedback))
        {
            if (selectedTradeId == tradeId)
            {
                SetAIFeedback(
                    "AI回答が空です。取引を再選択してください。"
                );
            }

            return;
        }

        Review review = GetOrCreateReview(tradeId);

        // 保存済み回答の上書き防止
        if (!string.IsNullOrWhiteSpace(review.aiFeedback))
        {
            pendingFeedback.Remove(tradeId);

            if (selectedTradeId == tradeId)
            {
                SetAIFeedback(review.aiFeedback);
            }

            return;
        }

        string oldFeedback = review.aiFeedback;
        string oldUpdatedAt = review.updatedAt;

        review.aiFeedback = feedback.Trim();

        review.updatedAt =
            DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss");

        if (SaveReviews())
        {
            pendingFeedback.Remove(tradeId);

            Debug.Log(
                "【AIフィードバック保存成功】" + tradeId
            );

            // 選択中の取引と一致する場合だけ表示
            if (selectedTradeId == tradeId)
            {
                SetAIFeedback(review.aiFeedback);
            }
        }
        else
        {
            review.aiFeedback = oldFeedback;
            review.updatedAt = oldUpdatedAt;

            // 再通信せず、回答を一時保持
            pendingFeedback[tradeId] = feedback;

            if (selectedTradeId == tradeId)
            {
                SetAIFeedback(
                    feedback +
                    "\n\n保存失敗：取引を再選択してください"
                );
            }
        }
    }

    // =====================================
    // 振り返り保存
    // =====================================

    public void SaveReflection()
    {
        if (!isActiveAndEnabled)
            return;

        if (loadFailed)
        {
            SetStatus("JSON読込エラーのため保存できません");
            return;
        }

        if (string.IsNullOrEmpty(selectedTradeId) ||
            reflectionInput == null)
        {
            SetStatus("先に取引を選択してください");
            return;
        }

        Review review = GetOrCreateReview(
            selectedTradeId
        );

        string oldReflection = review.reflection;
        string oldUpdatedAt = review.updatedAt;

        review.reflection = reflectionInput.text;

        review.updatedAt =
            DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss");

        if (SaveReviews())
        {
            SetStatus("振り返りを保存しました");
        }
        else
        {
            review.reflection = oldReflection;
            review.updatedAt = oldUpdatedAt;

            SetStatus("保存に失敗しました");
        }
    }

    // =====================================
    // JSON共通保存
    // =====================================

    private bool SaveReviews()
    {
        if (loadFailed)
            return false;

        try
        {
            string json = JsonUtility.ToJson(data, true);

            File.WriteAllText(SavePath, json);

            Debug.Log(
                "【振り返りJSON保存成功】" + SavePath
            );

            return true;
        }
        catch (Exception e)
        {
            Debug.LogError(
                "【振り返りJSON保存失敗】" + e.Message
            );

            return false;
        }
    }

    private Review FindReview(string tradeId)
    {
        return data.reviews.Find(
            r => r.tradeId == tradeId
        );
    }

    private Review GetOrCreateReview(string tradeId)
    {
        Review review = FindReview(tradeId);

        if (review == null)
        {
            review = new Review
            {
                tradeId = tradeId,
                reflection = "",
                aiFeedback = "",
                updatedAt = ""
            };

            data.reviews.Add(review);
        }

        return review;
    }

    private static string MakeLegacyId(
        string ticker,
        string dateTime,
        string type,
        int quantity,
        float price
    )
    {
        return ticker + "|" +
               dateTime + "|" +
               type + "|" +
               quantity + "|" +
               price.ToString(
                   "R",
                   CultureInfo.InvariantCulture
               );
    }

    private void SetStatus(string message)
    {
        if (statusText != null)
        {
            statusText.text = message;
        }
    }

    private void SetAIFeedback(string message)
    {
        if (aiFeedbackText != null)
        {
            aiFeedbackText.text = message;
        }
    }
}