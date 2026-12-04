import QtQuick
import QtQuick.Dialogs

ColorDialog {
    objectName: "tintPicker"
    title: "Custom tint"
    options: ColorDialog.DontUseNativeDialog
    onAccepted: preferences.change("tint", selectedColor.toString())

    function choose(initial) {
        selectedColor = initial
        open()
    }
}
