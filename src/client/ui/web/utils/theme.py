from streamlit_plugins.components.theme_changer.entity import (
    ThemeBaseDark,
    ThemeBaseLight,
    ThemeInfo,
    ThemeInput,
)

init_theme_data = dict(
    solarized_light=ThemeInput(
        name="Solarized Light",
        icon=":material/sunny_snowing:",
        order=0,
        themeInfo=ThemeInfo(
            base=ThemeBaseLight.base,
            primaryColor="#bb5a38",
            backgroundColor="#f4f3ed",
            secondaryBackgroundColor="#ecebe3",
            textColor="#3d3a2a",
            widgetBackgroundColor="#e8e7dd",
            widgetBorderColor="#d3d2ca",
            skeletonBackgroundColor="#ecebe4",
            bodyFont="Styrene B",
            codeFont="Fira Code",
            fontFaces=ThemeBaseLight.fontFaces,
        ),
    ),
    dracula_dark=ThemeInput(
        name="Dracula Dark",
        icon=":material/nights_stay:",
        order=1,
        themeInfo=ThemeInfo(
            base=ThemeBaseDark.base,
            primaryColor="#ff79c6",
            backgroundColor="#282a36",
            secondaryBackgroundColor="#44475a",
            textColor="#f8f8f2",
            widgetBackgroundColor="#21222c",
            widgetBorderColor="#6272a4",
            skeletonBackgroundColor="#383a59",
            bodyFont=ThemeBaseDark.bodyFont,
            codeFont=ThemeBaseDark.codeFont,
            fontFaces=ThemeBaseDark.fontFaces,
        ),
    ),
)
