
using UnityEngine;
using UnityEngine.UI;
using TMPro;
using System.IO;

public class CustomizePanelController : MonoBehaviour
{
    [Header("カスタマイズ画面")]
    [SerializeField] private GameObject customizePanel;

    [Header("一覧表示")]
    [SerializeField] private Transform content;
    [SerializeField] private GameObject customizeSlotPrefab;

    [Header("キャラクター一覧")]
    [SerializeField] private CustomizeCharacterData[] characters;

    [Header("背景一覧")]
    [SerializeField] private CustomizeBackgroundData[] backgrounds;

    [Header("ホーム画面の背景")]
    [SerializeField] private Image backgroundImage;

    public enum Category
    {
        Character,
        Background,
        Item
    }

    private Category currentCategory;

    private string selectedCharacterId = "character_000";
    private string selectedBackgroundId = "background_000";

    [System.Serializable]
    public class CustomizeSaveData
    {
        public string selectedCharacter = "character_000";
        public string selectedBackground = "background_000";
    }

    private CustomizeSaveData saveData = new CustomizeSaveData();

    private string savePath => Path.Combine(
        Application.streamingAssetsPath,
        "customize.json"
    );

    private void Start()
    {
        LoadCustomizeData();
        ApplyCharacter();
        ApplyBackground();
    }

    // カスタマイズ画面を開く
    public void OpenPanel()
    {
        LoadCustomizeData();

        ApplyCharacter();
        ApplyBackground();

        customizePanel.SetActive(true);

        ShowCharacter();
    }

    // カスタマイズ画面を閉じる
    public void ClosePanel()
    {
        customizePanel.SetActive(false);
    }

    // =========================
    // キャラクター一覧
    // =========================

    public void ShowCharacter()
    {
        currentCategory = Category.Character;

        ClearSlots();

        foreach (CustomizeCharacterData character in characters)
        {
            if (character == null)
                continue;

            GameObject slot = Instantiate(
                customizeSlotPrefab, content
            );

            slot.transform.Find("Thumbnail")
                .GetComponent<Image>().sprite =
                    character.thumbnail;

            slot.transform.Find("NameText")
                .GetComponent<TMP_Text>().text =
                    character.characterName;

            slot.transform.Find("SelectedText")
                .GetComponent<TMP_Text>().text =
                    character.characterId == selectedCharacterId
                    ? "選択中" : "";

            Button button = slot.GetComponent<Button>();

            button.onClick.RemoveAllListeners();

            button.onClick.AddListener(() =>
            {
                SelectCharacter(character);
            });
        }
    }

    private void SelectCharacter(CustomizeCharacterData selected)
    {
        if (selected == null || selected.live2DModel == null)
            return;

        selectedCharacterId = selected.characterId;

        ApplyCharacter();
        SaveCustomizeData();
        ShowCharacter();
    }

    private void ApplyCharacter()
    {
        foreach (CustomizeCharacterData character in characters)
        {
            if (character != null &&
                character.live2DModel != null)
            {
                character.live2DModel.SetActive(
                    character.characterId == selectedCharacterId
                );
            }
        }
    }

    // =========================
    // 背景一覧
    // =========================

    public void ShowBackground()
    {
        currentCategory = Category.Background;

        ClearSlots();

        foreach (CustomizeBackgroundData background in backgrounds)
        {
            if (background == null)
                continue;

            GameObject slot = Instantiate(
                customizeSlotPrefab, content
            );

            Image thumbnail = slot.transform.Find("Thumbnail")
                .GetComponent<Image>();

            thumbnail.sprite = background.backgroundSprite;
            thumbnail.preserveAspect = true;

            slot.transform.Find("NameText")
                .GetComponent<TMP_Text>().text =
                    background.backgroundName;

            slot.transform.Find("SelectedText")
                .GetComponent<TMP_Text>().text =
                    background.backgroundId == selectedBackgroundId
                    ? "選択中" : "";

            Button button = slot.GetComponent<Button>();

            button.onClick.RemoveAllListeners();

            button.onClick.AddListener(() =>
            {
                SelectBackground(background);
            });
        }
    }

    private void SelectBackground(CustomizeBackgroundData selected)
    {
        if (selected == null || selected.backgroundSprite == null)
            return;

        selectedBackgroundId = selected.backgroundId;

        ApplyBackground();
        SaveCustomizeData();
        ShowBackground();
    }

    private void ApplyBackground()
    {
        if (backgroundImage == null)
            return;

        foreach (CustomizeBackgroundData background in backgrounds)
        {
            if (background != null &&
                background.backgroundId == selectedBackgroundId &&
                background.backgroundSprite != null)
            {
                backgroundImage.sprite =
                    background.backgroundSprite;

                Debug.Log(
                    "[背景変更] " + selectedBackgroundId
                );

                return;
            }
        }
    }

    // =========================
    // アイテム一覧
    // =========================

    public void ShowItem()
    {
        currentCategory = Category.Item;

        ClearSlots();
    }

    // =========================
    // JSON保存
    // =========================

    private void SaveCustomizeData()
    {
        saveData.selectedCharacter = selectedCharacterId;
        saveData.selectedBackground = selectedBackgroundId;

        try
        {
            Directory.CreateDirectory(
                Application.streamingAssetsPath
            );

            string json = JsonUtility.ToJson(saveData, true);

            File.WriteAllText(savePath, json);

            Debug.Log(
                "[カスタマイズ保存成功] " +
                selectedCharacterId + " / " +
                selectedBackgroundId
            );
        }
        catch (System.Exception e)
        {
            Debug.LogError(
                "[カスタマイズ保存失敗] " + e
            );
        }
    }

    // =========================
    // JSON読み込み
    // =========================

    private void LoadCustomizeData()
    {
        try
        {
            if (File.Exists(savePath))
            {
                string json = File.ReadAllText(savePath);

                saveData =
                    JsonUtility.FromJson<CustomizeSaveData>(json)
                    ?? new CustomizeSaveData();
            }
            else
            {
                saveData = new CustomizeSaveData();
            }
        }
        catch (System.Exception e)
        {
            Debug.LogError(
                "[カスタマイズ読込失敗] " + e
            );

            saveData = new CustomizeSaveData();
        }

        selectedCharacterId =
            string.IsNullOrEmpty(saveData.selectedCharacter)
            ? "character_000"
            : saveData.selectedCharacter;

        selectedBackgroundId =
            string.IsNullOrEmpty(saveData.selectedBackground)
            ? "background_000"
            : saveData.selectedBackground;

        bool characterExists = System.Array.Exists(
            characters,
            character =>
                character != null &&
                character.characterId == selectedCharacterId &&
                character.live2DModel != null
        );

        if (!characterExists)
        {
            foreach (CustomizeCharacterData character in characters)
            {
                if (character != null &&
                    character.live2DModel != null)
                {
                    selectedCharacterId = character.characterId;
                    break;
                }
            }
        }

        if (!File.Exists(savePath))
        {
            SaveCustomizeData();
        }

        Debug.Log(
            "[カスタマイズ読込] " +
            selectedCharacterId + " / " +
            selectedBackgroundId
        );
    }

    // =========================
    // 一覧の初期化
    // =========================

    private void ClearSlots()
    {
        foreach (Transform child in content)
        {
            child.gameObject.SetActive(false);
            Destroy(child.gameObject);
        }
    }
}
