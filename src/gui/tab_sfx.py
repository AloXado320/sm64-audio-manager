import math
from dataclasses import dataclass

from Qt.QtWidgets import *
from Qt.QtGui import *
from Qt import QtCore
from qt_compat import *


from gui_misc import *
from gui_dynamic_table import *
append_parent_dir()
from misc import *
from sfx import *
from seq00 import *
from soundbank import *
from aiff import *
from seq_preview import SfxPreview

bankNames = (
    "Action",
    "Moving",
    "Voice",
    "General",
    "Environment",
    "Objects",
    "Air",
    "Menu",
)

bankDefaults = (
    "action",
    "moving",
    "mario",
    "general",
    "env",
    "obj",
    "air",
    "menu",
)

@dataclass
class SfxListEntry:
    sfxChunk: SequencePlayerChunk
    sfxID: int

definedFlags = (
    ("SOUND_VIBRATO", "Vibrato:"),
    ("SOUND_NO_VOLUME_LOSS", "No volume loss:"),
    ("SOUND_NO_PRIORITY_LOSS", "No priority loss:"),
    ("SOUND_CONSTANT_FREQUENCY", "Constant frequency:"),
)

# Small modal window for setting flags
# Contains checkboxes and a Save/Cancel button
class DefineFlagsWindow(QDialog):
    def __init__(self, parent, flags):
        super().__init__(parent)
        self.setWindowTitle("Set playback flags...")
        self.setModal(True)
        self.layout = QVBoxLayout()
        self.layout.setSpacing(0)
        self.setLayout(self.layout)
        self.flags = flags[:]

        # Flag checkboxes
        self.flagSettingsLayout = new_widget(self.layout, QGridLayout, spacing=10)
        grid_add_spacer(self.flagSettingsLayout, 0, 0)
        grid_add_spacer(self.flagSettingsLayout, 0, 3)

        row = 0
        for flag, desc in definedFlags:
            label = QLabel(text=desc, alignment=ALIGN_RIGHT)
            checkbox = QCheckBox()
            if flag in self.flags:
                checkbox.setChecked(True)
                self.flags.remove(flag)
            self.flagSettingsLayout.addWidget(label, row, 1)
            self.flagSettingsLayout.addWidget(checkbox, row, 2)
            fix_checkbox_palette(checkbox)
            row += 1

        # Other flags text field
        self.otherFlagsLayout = new_widget(self.layout, QHBoxLayout)
        otherFlagsLabel = QLabel(text="Other flags:")
        self.otherFlagsLayout.addWidget(otherFlagsLabel)
        self.otherFlags = QLineEdit()
        self.otherFlags.setText(" | ".join(self.flags))
        self.otherFlags.setMinimumWidth(150)
        self.otherFlagsLayout.addWidget(self.otherFlags)

        # Save/cancel buttons
        self.buttonLayout = new_widget(self.layout, QHBoxLayout)
        self.buttonLayout.addStretch(1)
        saveButton = QPushButton(text="Save")
        saveButton.clicked.connect(self.save_pressed)
        self.buttonLayout.addWidget(saveButton)
        self.buttonLayout.addStretch(1)
        cancelButton = QPushButton(text="Cancel")
        cancelButton.clicked.connect(self.reject)
        self.buttonLayout.addWidget(cancelButton)
        self.buttonLayout.addStretch(1)

    def save_pressed(self):
        for i in range(self.flagSettingsLayout.rowCount()):
            checkbox = self.flagSettingsLayout.itemAtPosition(i, 2)
            if checkbox.widget().isChecked():
                self.flags.append(definedFlags[i][0])
        otherFlags = self.otherFlags.text().strip()
        if otherFlags != "":
            self.flags.extend([flag.strip() for flag in otherFlags.split("|")])
        self.accept()

class ImportSfxTab(MainTab):
    # Create the regular page for importing sequences
    def create_page(self):
        init_sound_banks(self.decomp)
        self.selectedChunk = None
        self.selectedChannel = None

        self.layout = QHBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        self.setLayout(self.layout)

        self.sfxList = QTreeWidget()
        self.sfxList.setHeaderHidden(True)
        self.sfxList.setFixedWidth(200)


        self.load_sfx_list()
        self.sfxList.setCurrentItem(self.sfxList.topLevelItem(0))
        self.sfxList.itemSelectionChanged.connect(self.sfxlist_selection_changed)
        self.sfxList.itemChanged.connect(self.sfx_item_changed)
        self.layout.addWidget(self.sfxList)
        self.layout.setStretchFactor(self.sfxList, 0)

        # Create the scrollbar for the sound effect list
        vsb = QScrollBar(ORIENTATION_VERTICAL)
        self.sfxList.setVerticalScrollBar(vsb)

        optionsContent = QWidget()
        optionsLayout = QVBoxLayout()
        optionsLayout.setContentsMargins(8, 8, 8, 8)
        optionsLayout.setSpacing(5)
        optionsContent.setLayout(optionsLayout)
        optionsScroll = QScrollArea()
        optionsScroll.setWidgetResizable(True)
        optionsScroll.setFrameShape(FRAME_NO_FRAME)
        optionsScroll.setWidget(optionsContent)
        self.layout.addWidget(optionsScroll, 1)

        previewLayout = new_widget(optionsLayout, QHBoxLayout)
        previewLayout.addWidget(QLabel(text="Preview:"))
        self.sfxPreviewLength = QDoubleSpinBox()
        self.sfxPreviewLength.setRange(0.1, 30.0)
        self.sfxPreviewLength.setDecimals(1)
        self.sfxPreviewLength.setSingleStep(0.1)
        self.sfxPreviewLength.setValue(5.0)
        self.sfxPreviewLength.setSuffix(" s")
        self.sfxPreviewLength.setToolTip("Maximum preview length in seconds")
        previewLayout.addWidget(self.sfxPreviewLength)
        self.sfxAutoLength = QCheckBox(text="Detect length")
        self.sfxAutoLength.setToolTip("Set the preview length from the selected sound's layer_note1 delays (a release tail is added during preview)")
        self.sfxAutoLength.stateChanged.connect(self.update_sfx_preview_length)
        previewLayout.addWidget(self.sfxAutoLength)
        previewLayout.addStretch(1)
        self.sfxPlayButton = QPushButton(text="Play")
        self.sfxPlayButton.clicked.connect(self.play_sfx_preview)
        previewLayout.addWidget(self.sfxPlayButton)
        self.sfxStopButton = QPushButton(text="Stop")
        self.sfxStopButton.clicked.connect(self.stop_sfx_preview)
        previewLayout.addWidget(self.sfxStopButton)
        previewLayout.addStretch(1)

        addEntriesLabel = QLabel(text="Add/remove sound entries:")
        optionsLayout.addWidget(addEntriesLabel)
        soundFrame = self.create_sound_frame(optionsLayout)

        editLabel = QLabel(text="Edit/replace sound effect:")
        optionsLayout.addWidget(editLabel)
        editFrame = self.create_edit_frame(optionsLayout)

        soundDefinesLabel = QLabel(text="Sound defines:")
        optionsLayout.addWidget(soundDefinesLabel)
        defineFrame = self.create_define_frame(optionsLayout)

        self.infoLabel = QLabel(text="")
        self.infoLabel.setAlignment(ALIGN_CENTER)
        optionsLayout.addWidget(self.infoLabel)

        optionsLayout.addStretch(1)

        self.sfxPreview = SfxPreview(self, self.sfx_preview_state_changed)
        self.toggleRequiresChannel = (soundFrame, addEntriesLabel)
        self.toggleRequiresSound = (defineFrame, soundDefinesLabel, self.deleteButton, editFrame, editLabel)
        self.toggle_all_options()

    
    def create_sound_frame(self, layout):
        soundFrame = QFrame()
        soundLayout = QVBoxLayout()
        soundFrame.setLayout(soundLayout)
        layout.addWidget(soundFrame)
        soundFrame.setFrameShape(FRAME_STYLED_PANEL)

        # Sound name
        soundNameLayout = new_widget(soundLayout, QHBoxLayout, alignment=ALIGN_HCENTER)
        soundNameLabel = QLabel(text="New sound name:")
        soundNameLayout.addWidget(soundNameLabel, alignment=ALIGN_RIGHT)
        self.soundName = QLineEdit()
        self.soundName.setText("")
        self.soundName.setFixedWidth(170)
        soundNameLayout.addWidget(self.soundName, alignment=ALIGN_LEFT)

        buttonLayout = new_widget(soundLayout, QHBoxLayout)

        buttonLayout.addStretch(1)
        insertBelowButton = QPushButton(text="Insert below")
        buttonLayout.addWidget(insertBelowButton)
        insertBelowButton.clicked.connect(self.insert_below_pressed)

        buttonLayout.addStretch(1)
        insertAboveButton = QPushButton(text="Insert above")
        buttonLayout.addWidget(insertAboveButton)
        insertAboveButton.clicked.connect(self.insert_above_pressed)

        buttonLayout.addStretch(1)
        self.deleteButton = QPushButton(text="Delete")
        self.deleteButton.clicked.connect(self.delete_pressed)
        buttonLayout.addWidget(self.deleteButton)

        buttonLayout.addStretch(1)

        return soundFrame
    
    # Initialise values of an instrument dropdown
    def instrument_dropdown_set_values(self, instrumentDropdown, instID=0):
        instrumentDropdown.clear()
        instruments = get_instruments(self.decomp, instrumentDropdown.bankDropdown.currentText())
        targetInst = instruments[instID]
        # Filter out None values
        instruments = [instr for instr in instruments if instr is not None]
        # Remember that this shifts indices!
        instrumentDropdown.addItems(instruments)
        instrumentDropdown.setCurrentIndex(instruments.index(targetInst))

    def bank_dropdown_value_changed(self, bankDropdown):
        # Iterate over all instrument dropdowns.
        # Find all of them that match the bank command of this bank dropdown
        # and update their values
        for row in self.instTable.rows:
            instrumentDropdown = row[1]
            if instrumentDropdown.bankDropdown is bankDropdown:
                self.instrument_dropdown_set_values(instrumentDropdown)
                instrumentDropdown.setCurrentIndex(0)

    def get_sample_of_instrument(self, bank, instrument):
        sampleBank = get_sample_bank(self.decomp, bank)
        instData = get_instrument_data(self.decomp, bank, instrument)
        sampleName = instData.sound.name + ".aiff"
        sampleTuning = instData.sound.tuning
        samplePath = os.path.join(self.decomp, "sound", "samples", sampleBank, sampleName)
        return samplePath, sampleTuning

    def sfx_preview_sample(self, bank, instrument, tuning=0):
        samplePath, sampleTuning = self.get_sample_of_instrument(bank, instrument)
        sampleTuning += tuning
        play_sound_tuned(samplePath, sampleTuning)

    def play_instrument(self, index):
        instrumentDropdown = self.instTable.rows[index][1]
        bankDropdown = instrumentDropdown.bankDropdown

        bank = bankDropdown.currentText()
        instrument = instrumentDropdown.currentText()

        self.sfx_preview_sample(bank, instrument)

    def play_instrument_replace(self):
        bank = self.replaceBankDropdown.currentText()
        instrument = self.replaceInstrumentDropdown.currentText()

        self.sfx_preview_sample(bank, instrument, self.replaceTuning.value())

    def add_instrument_row(self, grid, data, index):
        bank = None
        if data[0] is not None:
            grid.addWidget(QLabel(text="Bank:"), index, 1)
            bank = QComboBox()
            bank.command = data[0]
            bank.addItems(get_sfx_banks(self.decomp))
            bank.setCurrentIndex(data[0].bank)
            bank.currentIndexChanged.connect(lambda: self.bank_dropdown_value_changed(bank))
            grid.addWidget(bank, index, 2)

        grid.addWidget(QLabel(text="Instrument:"), index, 4)
        instrument = QComboBox()
        instrument.command = data[2]
        if bank is None:
            for row in self.instTable.rows:
                if row[0] is not None and row[0].command is data[1]:
                    instrument.bankDropdown = row[0]
                    break
        else:
            instrument.bankDropdown = bank
        self.instrument_dropdown_set_values(instrument, data[2].instrument)
        grid.addWidget(instrument, index, 5)

        playButton = QPushButton(text="Play...")
        grid.addWidget(playButton, index, 7)
        playButton.clicked.connect(lambda: self.play_instrument(index))

        return (bank, instrument)

    def init_inst_rows(self, instrumentCmds):
        data = []
        # Sort commands by bank first, then instrument
        instrumentCmds.sort(key=lambda x: (x.bank.bank, x.instrument))
        # Only the first instrument in each bank shows the bank number
        curBankCmd = None
        for cmd in instrumentCmds:
            if cmd.bank != curBankCmd:
                curBankCmd = cmd.bank
                data.append((curBankCmd, curBankCmd, cmd))
            else:
                data.append((None,       curBankCmd, cmd))
        self.instTable.create_rows(data)

    def save_instrument_edits(self):
        try:
            self.clear_info_message()
            for row in self.instTable.rows:
                bankDropdown = row[0]
                instrumentDropdown = row[1]
                
                # update bank commands
                if bankDropdown is not None:
                    bankCmd = bankDropdown.command
                    bankCmd.bank = bankDropdown.currentIndex()
                
                # update instrument commands
                instCmd = instrumentDropdown.command
                instruments = get_instruments(self.decomp, instrumentDropdown.bankDropdown.currentText())
                instCmd.instrument = instruments.index(instrumentDropdown.currentText())

            # Save changes
            self.mainWindow.write_seq00()
            self.set_info_message("Saved!", COLOR_GREEN)
        except AudioManagerException as e:
            self.set_info_message("Error: " + str(e), COLOR_RED)

    def replace_sound(self):
        try:
            soundName = self.selectedChunk.name

            bankName = self.replaceBankDropdown.currentText()
            instName = self.replaceInstrumentDropdown.currentText()

            bank = self.replaceBankDropdown.currentIndex()
            instruments = get_instruments(self.decomp, bankName)
            instrument = instruments.index(instName)

            tuning = self.replaceTuning.value()
            volume = self.replaceVolume.value()
            continuous = self.replaceContinuousCheckbox.isChecked()

            # Get duration from sample, in seconds
            samplePath, _ = self.get_sample_of_instrument(bankName, instName)
            duration = get_aiff_duration(samplePath)

            newChunk = create_new_sound(self.chunkDictionary, soundName, bank, instrument, duration, tuning, volume, continuous)
            self.mainWindow.write_seq00()

            # Update selected chunk
            self.selectedChunk = newChunk
            item = self.sfxList.currentItem()
            item.sfxListEntry.sfxChunk = newChunk

            self.sfxlist_selection_changed()
            self.continuousCheckbox.setChecked(continuous)

            self.set_info_message("Sound replaced!", COLOR_GREEN)
        except AudioManagerException as e:
            self.set_info_message("Error: " + str(e), COLOR_RED)

    def create_edit_frame(self, layout):
        # Contains two tabs, one for editing sound properties and one for replacing the sound data
        editTabs = QTabWidget()
        layout.addWidget(editTabs)

        editFrame = QFrame()
        editLayout = QVBoxLayout()
        editFrame.setLayout(editLayout)
        editTabs.addTab(editFrame, "Edit...")

        self.instTable = GuiDynamicTable(editLayout, self.add_instrument_row, noRowsWidget = QLabel(text="This sound is empty!", alignment=ALIGN_CENTER), spacers=[0,3,6,8])

        saveInstButton = QPushButton(text="Save...")
        editLayout.addWidget(saveInstButton, alignment=ALIGN_HCENTER)
        saveInstButton.clicked.connect(self.save_instrument_edits)

        replaceFrame = QFrame()
        replaceLayout = QVBoxLayout()
        replaceLayout.setSpacing(5)
        replaceFrame.setLayout(replaceLayout)
        editTabs.addTab(replaceFrame, "Replace...")

        instrumentLayout = new_widget(replaceLayout, QHBoxLayout)
        instrumentLayout.setContentsMargins(0, 0, 0, 0)
        instrumentLayout.addStretch(1)
        instrumentLayout.addWidget(QLabel(text="Bank:"))
        self.replaceBankDropdown = QComboBox()
        self.replaceBankDropdown.addItems(get_sfx_banks(self.decomp))
        instrumentLayout.addWidget(self.replaceBankDropdown)

        instrumentLayout.addStretch(1)
        instrumentLayout.addWidget(QLabel(text="Instrument:"))
        self.replaceInstrumentDropdown = QComboBox()
        self.replaceInstrumentDropdown.bankDropdown = self.replaceBankDropdown
        self.instrument_dropdown_set_values(self.replaceInstrumentDropdown)
        self.replaceBankDropdown.currentIndexChanged.connect(lambda: self.instrument_dropdown_set_values(self.replaceInstrumentDropdown))
        instrumentLayout.addWidget(self.replaceInstrumentDropdown)

        instrumentLayout.addStretch(1)
        replacePlayButton = QPushButton(text="Play...")
        instrumentLayout.addWidget(replacePlayButton)
        replacePlayButton.clicked.connect(self.play_instrument_replace)
        instrumentLayout.addStretch(1)

        parameterLayout = new_widget(replaceLayout, QHBoxLayout)
        parameterLayout.setContentsMargins(0, 0, 0, 0)
        parameterLayout.addStretch(1)

        parameterLayout.addWidget(QLabel(text="Tuning:"))
        self.replaceTuning = QSpinBox()
        self.replaceTuning.setRange(-32, 32)
        self.replaceTuning.setValue(0)
        parameterLayout.addWidget(self.replaceTuning)
        parameterLayout.addStretch(1)

        parameterLayout.addWidget(QLabel(text="Volume:"))
        self.replaceVolume = QSpinBox()
        self.replaceVolume.setRange(0, 127)
        self.replaceVolume.setValue(127)
        parameterLayout.addWidget(self.replaceVolume)
        parameterLayout.addStretch(1)

        parameterLayout.addWidget(QLabel(text="Continuous:"))
        self.replaceContinuousCheckbox = QCheckBox()
        parameterLayout.addWidget(self.replaceContinuousCheckbox)
        fix_checkbox_palette(self.replaceContinuousCheckbox)
        parameterLayout.addStretch(1)

        add_centered_button_to_layout(replaceLayout, "Replace!", self.replace_sound)

        return editTabs

    def toggle_all_options(self):
        self.toggle_options(self.toggleRequiresChannel, self.selectedChannel is not None)
        self.toggle_options(self.toggleRequiresSound, self.selectedChunk is not None)
        if hasattr(self, "sfxPreview"):
            self.update_preview_buttons(self.sfxPreview.is_playing())


    def update_preview_buttons(self, playing):
        selected = self.selectedChunk is not None
        self.sfxPlayButton.setEnabled(selected and not playing)
        self.sfxStopButton.setEnabled(selected and playing)


    def sfx_preview_state_changed(self, playing):
        self.update_preview_buttons(playing)
        if not playing and self.infoLabel.text() == "Playing preview...":
            self.clear_info_message()


    # Update the preview length when auto-detection is toggled
    def update_sfx_preview_length(self, *args):
        auto = self.sfxAutoLength.isChecked()
        self.sfxPreviewLength.setEnabled(not auto)
        if not auto:
            return

        length = self.detect_sfx_length()
        if length is not None:
            self.sfxPreviewLength.setValue(length)


    # Estimate the sound length from the layer_note1 delays of its layers
    def detect_sfx_length(self):
        if self.selectedChunk is None:
            return None

        layers = []
        for line in self.selectedChunk.lines:
            if line_is_command(line, "chan_setlayer") and line.active and line.reference is not None:
                if line.reference.type == CHUNK_TYPE_LAYER and line.reference not in layers:
                    layers.append(line.reference)

        if not layers:
            for child in self.selectedChunk.children:
                if child.type == CHUNK_TYPE_LAYER and child not in layers:
                    layers.append(child)

        if not layers:
            return None

        maxTicks = max((self.layer_note_ticks(layer) for layer in layers), default=0)
        if maxTicks <= 0:
            return None

        seconds = maxTicks / self.sequence_ticks_per_second()
        # Round up so the preview does not cut off the final note
        return max(0.1, math.ceil(seconds * 10.0) / 10.0)


    # Approximate the sequence tick rate used by the US audio engine
    def sequence_ticks_per_second(self):
        bpm = 120
        mainChunk = self.chunkDictionary.dictionary.get("sequence_start")
        if mainChunk is not None:
            for line in mainChunk.lines:
                if type(line) == str and line.startswith("seq_settempo"):
                    parts = line.split()
                    if len(parts) >= 2:
                        try:
                            bpm = int(parts[1], 0)
                        except ValueError:
                            pass
                    break

        # US PC audio: ~4 updates per 60 Hz frame, internal tempo = BPM * 48,
        # and gTempoInternalToExternal is about 14356.
        return max(1.0, bpm * 48.0 * 240.0 / 14356.0)


    # Sum the layer_note1 delays in one layer, following layer calls
    def layer_note_ticks(self, chunk, checked=None):
        if checked is None:
            checked = []
        if chunk in checked:
            return 0
        checked.append(chunk)

        ticks = 0
        referencedLayers = set()
        for line in chunk.lines:
            if type(line) == str and line.startswith("layer_note1"):
                parts = line.split(",")
                if len(parts) >= 2:
                    try:
                        ticks += int(parts[1].strip(), 0)
                    except ValueError:
                        pass
            elif type(line) == ReferenceCommand and line.active:
                commandName = referenceCommands[line.commandID][0]
                if line.reference is None:
                    continue
                if commandName == "layer_call":
                    ticks += self.layer_note_ticks(line.reference, checked)
                    referencedLayers.add(line.reference)
                elif commandName == "layer_jump":
                    # Looping layer: count one pass but do not follow the jump
                    referencedLayers.add(line.reference)

        for child in chunk.children:
            if child not in referencedLayers and child.type == CHUNK_TYPE_LAYER:
                ticks += self.layer_note_ticks(child, checked)

        return ticks


    # Preview the selected sound effect through libaseq
    def play_sfx_preview(self):
        item = self.sfxList.currentItem()
        if item is None or not hasattr(item, "sfxListEntry") or self.selectedChunk is None:
            return

        if self.currentDefines:
            bank = self.currentDefines[0][4]
            priority = self.currentDefines[0][1]
            flags = evaluate_sound_flags(self.currentDefines[0][2])
        else:
            bank = self.selectedChannel.banks[0]
            priority = 0x80
            flags = 0 if self.selectedChunk.check_loop() else 0x80

        self.clear_info_message()
        self.set_info_message("Rendering preview...", COLOR_WHITE)

        QApplication.setOverrideCursor(WAIT_CURSOR)
        QApplication.processEvents()
        try:
            self.sfxPreview.play(self.decomp, bank, item.sfxListEntry.sfxID, priority, flags,
                                 seconds=self.sfxPreviewLength.value())
        except Exception as e:
            self.sfxPreview.stop()
            self.set_info_message("Error: " + str(e), COLOR_RED)
            self.update_preview_buttons(False)
            return
        finally:
            QApplication.restoreOverrideCursor()

        self.set_info_message("Playing preview...", COLOR_GREEN)
        self.update_preview_buttons(True)


    def stop_sfx_preview(self):
        self.sfxPreview.stop()
        self.clear_info_message()
        self.update_preview_buttons(False)

    # Determine default name for sound based on selected chunk
    def update_sound_name(self):
        # Strip numbers from right side of name
        if self.selectedChunk is None:
            # Get index of self.selectedChannel in the list
            index = self.sfxList.indexOfTopLevelItem(self.selectedChannel)
            if index < len(bankDefaults):
                name = f"sound_{bankDefaults[index]}_1"
            else:
                name = "sound_new_1"
        else:
            name = self.selectedChunk.name[1:]
        self.soundName.setText(get_new_name(name, self.chunkDictionary.sound_name_in_use))

    # When a new sequence is selected, update some of the info on the right
    def sfxlist_selection_changed(self):
        if hasattr(self, "sfxPreview"):
            self.sfxPreview.stop()
        item = self.sfxList.currentItem()
        if not hasattr(item, 'sfxListEntry'):
            # Channel selected
            self.selectedChunk = None
            self.selectedChannel = item
            self.defineTable.clear_rows()
        else:
            # Sfx selected
            self.selectedChunk = item.sfxListEntry.sfxChunk
            self.selectedChannel = item.parent()
            self.init_define_rows(item.sfxListEntry)
            self.init_inst_rows(self.selectedChunk.get_instrument_commands())

        self.toggle_all_options()
        self.update_sound_name()
        if hasattr(self, "sfxAutoLength") and self.sfxAutoLength.isChecked():
            self.update_sfx_preview_length()


    # Reload the sound effect list widget
    def load_sfx_list(self):
        self.sfxList.blockSignals(True)
        # Check if the sequence list tree widget is already loaded and clear it
        if len(self.sfxList.children()) > 0:
            self.sfxList.clear()

        parsedChannelTables = []
        for channelEntry in self.chunkDictionary.bankTable:
            # Only show one entry for each table, skip duplicates
            table = channelEntry.table.name
            if table in parsedChannelTables:
                continue
            parsedChannelTables.append(table)

            # New top level item for every channel
            bankItem = QTreeWidgetItem(self.sfxList)
            banks = channelEntry.banks
            bankItem.banks = banks

            if len(banks) > 1:
                text = "Channels %s" % ("/".join([str(bank) for bank in banks]))
            else:
                text = "Channel %d" % (banks[0])
            smallestBank = min(banks)
            if (smallestBank < len(bankNames)):
                text += " (%s)" % (bankNames[smallestBank])
            bankItem.setText(0, text)

            # Add children for each sfx
            tableChunk = channelEntry.table
            allSfx = self.chunkDictionary.get_all_sound_refs_from_channel(tableChunk)
            for i, sfx in enumerate(allSfx):
                sfxItem = QTreeWidgetItem(bankItem)
                sfxItem.setText(0, sfx.name[1:])
                sfxItem.sfxListEntry = SfxListEntry(sfx, i)
                sfxItem.setFlags(sfxItem.flags() | ITEM_IS_EDITABLE)

        self.sfxList.blockSignals(False)

    # Update IDs for all children of a bank list item
    def update_sfx_ids(self, bankItem):
        for i in range(bankItem.childCount()):
            sfxItem = bankItem.child(i)
            sfxItem.sfxListEntry.sfxID = i


    # Delete currently selected sfx
    def delete_pressed(self):
        self.clear_info_message()
        item = self.sfxList.currentItem()
        channel = item.parent()

        delete_sfx(self.decomp, self.chunkDictionary, channel.banks, item.sfxListEntry.sfxID)
        self.mainWindow.write_seq00()
        
        # Delete the item from the list
        channel.removeChild(item)
        self.update_sfx_ids(channel)

        self.sfxlist_selection_changed()

    # Create and insert a new sfx entry in the current channel at the given index
    def insert_sfx_entry(self, index):
        self.clear_info_message()
        try:
            newChunkName = self.soundName.text().strip()
            validate_name(newChunkName, "sound name")
            newChunk = insert_sfx(self.decomp, self.chunkDictionary, self.selectedChannel.banks, index, "." + newChunkName)
            self.mainWindow.write_seq00()

            self.sfxList.blockSignals(True)
            # Create new list item
            child = QTreeWidgetItem()
            child.setText(0, newChunkName)
            child.sfxListEntry = SfxListEntry(newChunk, index)
            child.setFlags(child.flags() | ITEM_IS_EDITABLE)
            # Insert list item
            self.selectedChannel.insertChild(index, child)
            self.update_sfx_ids(self.selectedChannel)
            self.sfxList.blockSignals(False)
            self.sfxList.setCurrentItem(child)
        except AudioManagerException as e:
            self.set_info_message("Error: " + str(e), COLOR_RED)
            return

    def insert_above_pressed(self):
        if self.selectedChunk is None:
            index = 0
        else:
            item = self.sfxList.currentItem()
            index = self.selectedChannel.indexOfChild(item)
        self.insert_sfx_entry(index)

    def insert_below_pressed(self):
        if self.selectedChunk is None:
            index = self.selectedChannel.childCount()
        else:
            item = self.sfxList.currentItem()
            index = self.selectedChannel.indexOfChild(item) + 1
        self.insert_sfx_entry(index)

    # Rename currently selected sfx
    def sfx_item_changed(self, sfxItem):
        self.clear_info_message()
        try:
            # Validate name
            name = sfxItem.text(0)
            validate_name(name, "sound name")

            oldName = self.selectedChunk.name
            self.selectedChunk.name = "." + name

            self.chunkDictionary.change_sound_name(oldName, self.selectedChunk.name)
            self.mainWindow.write_seq00()

        except AudioManagerException as e:
            sfxItem.setText(0, self.selectedChunk.name[1:])
            self.set_info_message("Error: " + str(e), COLOR_RED)
            return
        


    # ================= DEFINES ==================

    # Create the frame for the sound define data
    def create_define_frame(self, layout):
        defineFrame = QFrame()
        self.defineLayout = QVBoxLayout()
        defineFrame.setLayout(self.defineLayout)
        layout.addWidget(defineFrame)
        defineFrame.setFrameShape(FRAME_STYLED_PANEL)

        continuousLayout = new_widget(self.defineLayout, QHBoxLayout)
        continuousLayout.addWidget(QLabel(text="Continuous:"))
        self.continuousCheckbox = QCheckBox()
        continuousLayout.addWidget(self.continuousCheckbox)
        fix_checkbox_palette(self.continuousCheckbox)
        self.continuousCheckbox.stateChanged.connect(self.continuous_checkbox_changed)

        # Orange warning message
        self.continuousWarningLabel = QLabel(text="")
        # Set color
        palette = self.continuousWarningLabel.palette()
        palette.setColor(PALETTE_WINDOW_TEXT, COLOR_ORANGE)
        self.continuousWarningLabel.setPalette(palette)

        continuousLayout.addStretch(1)
        continuousLayout.addWidget(self.continuousWarningLabel)

        self.defineTable = GuiDynamicTable(self.defineLayout, self.add_define_row, noRowsWidget = QLabel(text="This sound has no defines...", alignment=ALIGN_CENTER), spacers=[])

        # Two buttons for adding and saving
        buttonLayout = new_widget(self.defineLayout, QHBoxLayout)
        addDefineButton = QPushButton(text="Add...")
        addDefineButton.clicked.connect(self.add_new_define)
        buttonLayout.addStretch(1)
        buttonLayout.addWidget(addDefineButton)

        saveDefinesButton = QPushButton(text="Save...")
        saveDefinesButton.clicked.connect(self.update_defines)
        buttonLayout.addStretch(1)
        buttonLayout.addWidget(saveDefinesButton)
        buttonLayout.addStretch(1)

        return defineFrame

    # Parse string of flags into list
    def parse_flags(self, flags):
        self.continuousCheckbox.blockSignals(True)
        if flags == "0":
            self.continuousCheckbox.setChecked(True)
            self.continuousCheckbox.blockSignals(False)
            return []
        flagList = [flag.strip() for flag in flags.split("|")]
        if "SOUND_DISCRETE" in flagList:
            self.continuousCheckbox.setChecked(False)
            flagList.remove("SOUND_DISCRETE")
        else:
            self.continuousCheckbox.setChecked(True)
        self.continuousCheckbox.blockSignals(False)
        return flagList

    # Turn list back into string
    def construct_flags(self, flagList):
        if not self.continuousCheckbox.isChecked():
            flagList.append("SOUND_DISCRETE")
        if len(flagList) == 0:
            return "0"
        return " | ".join(flagList)
    
    def update_define_data(self, index):
        curRow = self.defineTable.rows[index]
        self.currentDefines[index][0] = curRow[0].text()
        self.currentDefines[index][1] = curRow[1].value()
        self.currentDefines[index][2] = self.construct_flags(curRow[2].flagsValue)

        bankIndex = 0 if curRow[3] is None else curRow[3].currentIndex()
        self.currentDefines[index][4] = self.currentDefines[index][3][bankIndex]

    def continuous_checkbox_changed(self):
        for i in range(len(self.currentDefines)):
            self.update_define_data(i)
        self.update_continuous_warning()

    # Add a new define row
    def add_define_row(self, grid, data, index):
        name = data[0]
        priority = data[1]
        flags = data[2]
        banks = data[3]
        bank = data[4]

        if len(banks) > 1:
            offset = 1
        else:
            offset = 0

        trashButton = QPushButton(text="X")
        trashButton.clicked.connect(lambda: self.delete_define_row(index))
        trashButton.setFixedSize(25, 25)
        grid.addWidget(trashButton, index, 1)

        defineBank = None
        if offset:
            defineBank = QComboBox()
            defineBank.addItems(["Chn. "+str(bank) for bank in banks])
            defineBank.setCurrentIndex(banks.index(bank) if bank is not None else 0)
            defineBank.currentIndexChanged.connect(lambda: self.update_define_data(index))
            grid.addWidget(defineBank, index, 2)

        defineName = QLineEdit()
        grid.addWidget(defineName, index, 2+offset)
        defineName.setFixedWidth(200)
        defineName.setText(name)
        defineName.textChanged.connect(lambda: self.update_define_data(index))

        grid.addWidget(QLabel(text="Priority:"), index, 4+offset)

        definePriority = QSpinBox()
        definePriority.setAlignment(ALIGN_RIGHT)
        grid.addWidget(definePriority, index, 5+offset)
        definePriority.setMinimum(0)
        definePriority.setMaximum(255)
        definePriority.setValue(priority)
        definePriority.setFixedWidth(50)
        definePriority.valueChanged.connect(lambda: self.update_define_data(index))

        defineFlags = QPushButton(text="Set flags...")
        defineFlags.flagsValue = self.parse_flags(flags)
        defineFlags.clicked.connect(lambda: self.define_flags_open_window(index, defineFlags))
        grid.addWidget(defineFlags, index, 7+offset)

        return [defineName, definePriority, defineFlags, defineBank]

    def delete_define_row(self, index):
        self.currentDefines.pop(index)
        self.defineTable.create_rows(self.currentDefines)

    def construct_sfx_data(self, sfxListEntry, define):
        validate_name(define[0], "define name")
        # Construct SFX data from the define row
        sfx = Sfx(
            define=define[0],
            bank=define[4],
            id=sfxListEntry.sfxID,
            priority=define[1],
            flags=define[2]
        )
        return sfx
    
    def update_defines(self):
        try:
            item = self.sfxList.currentItem()
            channel = item.parent()
            # Construct list of new Sfx entries
            newSfxs = [self.construct_sfx_data(item.sfxListEntry, define) for define in self.currentDefines]
            modify_sfx_defines(self.decomp, channel.banks, item.sfxListEntry.sfxID, newSfxs)
            self.init_define_rows(item.sfxListEntry)
            self.set_info_message("Saved!", COLOR_GREEN)
            pass
        except AudioManagerException as e:
            self.set_info_message("Error: " + str(e), COLOR_RED)

    def define_name_in_use(self, name):
        for row in self.defineTable.rows:
            if row[0].text() == name:
                return True
        if name in get_all_sfx_define_names(read_sfx_file(self.decomp)):
            return True
        return False

    # Determine default name for define
    def get_new_define_name(self):
        return get_new_name(self.selectedChunk.name[1:].upper(), self.define_name_in_use, "SOUND_")
    
    def add_new_define(self):
        item = self.sfxList.currentItem()
        channel = item.parent()
        self.currentDefines.append([self.get_new_define_name(), 128, "0", channel.banks, channel.banks[0]])
        self.defineTable.append_new_row(self.currentDefines[-1])

    def update_continuous_warning(self):
        checkboxContinuous = self.continuousCheckbox.isChecked()
        chunkContinuous = self.selectedChunk.check_loop()
        if checkboxContinuous == chunkContinuous:
            self.continuousWarningLabel.setText("")
        elif checkboxContinuous:
            self.continuousWarningLabel.setText("Warning: The sound effect's miniseq has no loop!")
        else:
            self.continuousWarningLabel.setText("Warning: The sound effect's miniseq has a loop!")

    def init_define_rows(self, sfxListEntry=None):
        if sfxListEntry is None:
            self.defineTable.clear_rows()
            return

        sounds_h = read_sfx_file(self.decomp)
        self.currentDefines = []

        if len(self.selectedChannel.banks) > 1:
            self.defineTable.spacers = [0, 4, 7, 9]
        else:
            self.defineTable.spacers = [0, 3, 6, 8]

        for bank in self.selectedChannel.banks:
            sfxs = get_sfx_defines_from_id(sounds_h, bank, sfxListEntry.sfxID)

            for sfx in sfxs:
                self.currentDefines.append([sfx.define, sfx.priority, sfx.flags, self.selectedChannel.banks, bank])
        self.defineTable.create_rows(self.currentDefines)
        if len(self.currentDefines) == 0:
            self.continuousCheckbox.setChecked(self.selectedChunk.check_loop())
        self.update_continuous_warning()

    # Open dialog window for setting flags
    def define_flags_open_window(self, index, button):
        self.clear_info_message()
        dialog = DefineFlagsWindow(self.mainWindow, button.flagsValue)
        if qt_exec(dialog):
            button.flagsValue = dialog.flags
            self.update_define_data(index)