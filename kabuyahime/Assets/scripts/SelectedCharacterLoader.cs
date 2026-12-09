
using UnityEngine;
using UnityEngine.UI;
using System.IO;

public class SelectedCharacterLoader : MonoBehaviour
{
    [Header("キャラクター一覧")]
    [SerializeField] private CustomizeCharacterData[] characters;

    [Header("背景一覧")]
    [SerializeField] private CustomizeBackgroundData[] backgrounds;

    [Header("ホーム画面の背景")]
    [SerializeField] private Image backgroundImage;

    [System.Serializable]
    private class CustomizeSaveData
    {
        public string selectedCharacter = "character_000";
        public string selectedBackground = "background_001";
    }

    private string savePath => Path.Combine(
        Application.streamingAssetsPath,
        "customize.json"
    );

    // オブジェクトが有効になるたびに読み込む
    private void OnEnable()
    {
        LoadCharacter();
    }

    public void LoadCharacter()
    {
        CustomizeSaveData data = new CustomizeSaveData();

        try
        {
            if (File.Exists(savePath))
            {
                string json = File.ReadAllText(savePath);

                data = JsonUtility.FromJson<CustomizeSaveData>(json)
                    ?? new CustomizeSaveData();
            }
        }
        catch (System.Exception e)
        {
            Debug.LogError(
                "[カスタマイズ読込失敗] " + e.Message
            );
        }

        ApplyCharacter(data.selectedCharacter);
        ApplyBackground(data.selectedBackground);
    }

    // キャラクター反映
    private void ApplyCharacter(string selectedCharacterId)
    {
        if (characters == null || characters.Length == 0)
            return;

        CustomizeCharacterData selected = System.Array.Find(
            characters,
            character =>
                character != null &&
                character.characterId == selectedCharacterId &&
                character.live2DModel != null
        );

        // 登録されていない場合は最初の有効なモデル
        if (selected == null)
        {
            selected = System.Array.Find(
                characters,
                character =>
                    character != null &&
                    character.live2DModel != null
            );
        }

        if (selected == null)
        {
            Debug.LogWarning("Live2Dモデルが未登録です");
            return;
        }

        foreach (CustomizeCharacterData character in characters)
        {
            if (character != null &&
                character.live2DModel != null)
            {
                character.live2DModel.SetActive(
                    character.live2DModel == selected.live2DModel
                );
            }
        }

        Debug.Log(
            "[表示キャラクター] " + selected.characterId
        );
    }

    // 背景反映
    private void ApplyBackground(string selectedBackgroundId)
    {
        if (backgroundImage == null ||
            backgrounds == null ||
            backgrounds.Length == 0)
        {
            return;
        }

        CustomizeBackgroundData selected = System.Array.Find(
            backgrounds,
            background =>
                background != null &&
                background.backgroundId == selectedBackgroundId &&
                background.backgroundSprite != null
        );

        // 登録されていない場合は最初の有効な背景
        if (selected == null)
        {
            selected = System.Array.Find(
                backgrounds,
                background =>
                    background != null &&
                    background.backgroundSprite != null
            );
        }

        if (selected == null)
            return;

        backgroundImage.sprite = selected.backgroundSprite;

        Debug.Log(
            "[表示背景] " + selected.backgroundId
        );
    }
}
