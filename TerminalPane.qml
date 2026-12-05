import QtQuick
import QtQuick.Controls
Rectangle {
 id:panel
 readonly property var terminal:typeof terminalBridge === "undefined" ? null : terminalBridge
 property bool opened:false
 anchors.fill:parent;visible:opened;color:"#111922"
 function open(){opened=true;if(terminal)terminal.open();entry.forceActiveFocus();keyboardEditor.setTarget(entry);keyboard.opened=true}
 function send(){if(terminal)terminal.submit(entry.text);entry.clear();entry.forceActiveFocus()}
 function special(key){if(terminal)terminal.key(key,entry.text);entry.clear();entry.forceActiveFocus()}
 MouseArea{anchors.fill:parent}
 Text{x:32;y:20;text:"Terminal · dverkauf";font.pixelSize:28;color:"#f3ddb1"}
 Button{x:960;y:12;width:288;height:54;text:"Close shell · Back";onClicked:{entry.clear();keyboard.opened=false;if(panel.terminal)panel.terminal.shutdown();panel.opened=false}}
 ScrollView{
  id:scroll;x:32;y:76;width:1216;height:keyboard.opened?142:440;clip:true
  TextArea{id:transcript;readOnly:true;text:panel.terminal?panel.terminal.output:"";textFormat:TextEdit.PlainText;wrapMode:TextEdit.WrapAnywhere;font.family:"monospace";font.pixelSize:17;color:"#edf2f5";background:Rectangle{color:"#0a1017"}
   onTextChanged:cursorPosition=length
  }
 }
 Row{x:32;y:keyboard.opened?224:524;spacing:8
  Repeater{model:[{name:"Ctrl+C",key:"interrupt"},{name:"Tab",key:"tab"},{name:"↑",key:"up"},{name:"↓",key:"down"},{name:"←",key:"left"},{name:"→",key:"right"},{name:"Ctrl+D",key:"eof"}]
   Button{required property var modelData;width:112;height:44;text:modelData.name;focusPolicy:Qt.NoFocus;onClicked:panel.special(modelData.key)}
  }
  Button{width:220;height:44;text:"Touch keyboard";focusPolicy:Qt.NoFocus;onClicked:{entry.forceActiveFocus();keyboardEditor.setTarget(entry);keyboard.opened=true}}
 }
 TextField{
  id:entry;objectName:"terminalInput";x:32;y:keyboard.opened?278:578;width:1050;height:52
  enabled:panel.terminal!==null && panel.terminal.running
  echoMode:panel.terminal && panel.terminal.secret ? TextInput.Password:TextInput.Normal
  inputMethodHints:Qt.ImhNoPredictiveText|Qt.ImhNoAutoUppercase|Qt.ImhSensitiveData
  maximumLength:8192;font.pixelSize:21;placeholderText:"Command or response · Enter to send"
  onActiveFocusChanged:if(activeFocus)keyboardEditor.setTarget(entry)
  onAccepted:panel.send()
  TapHandler{onTapped:{entry.forceActiveFocus();keyboardEditor.setTarget(entry);keyboard.opened=true}}
 }
 Button{x:1094;y:keyboard.opened?278:578;width:154;height:52;text:"Enter";focusPolicy:Qt.NoFocus;onClicked:panel.send()}
 KeyboardPanel{id:keyboard;x:32;y:360;width:1216;editor:typeof keyboardEditor === "undefined"?null:keyboardEditor}
}
