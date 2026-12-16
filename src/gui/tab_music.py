import os


from Qt.QtWidgets import *
from Qt.QtGui import *
from Qt import QtCore
from qt_compat import *


from gui_misc import *
from gui_sample_import import *
append_parent_dir()
from misc import *
from main import *
from soundbank import *
from seq_preview import SequencePreview


class MusicTab(MainTab):
    # Create the music page: edit existing sequences and import new ones
    def create_page(self):
        self.sequences = scan_all_sequences(self.decomp)
        self.currentSeqId = 0
        self.chosenSamplePath = None

        self.layout = QHBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        self.setLayout(self.layout)

        self.seqList = QTreeWidget()
        self.seqList.setHeaderHidden(True)
        self.seqList.setRootIsDecorated(False)
        self.seqList.setFixedWidth(200)

        self.load_seq_list()
        self.seqList.setCurrentItem(self.seqList.topLevelItem(0))
        self.seqList.itemSelectionChanged.connect(self.seqlist_selection_changed)
        self.layout.addWidget(self.seqList)
        self.layout.setStretchFactor(self.seqList, 0)

        # Create the scrollbar for the sequence list
        vsb = QScrollBar(ORIENTATION_VERTICAL)
        self.seqList.setVerticalScrollBar(vsb)

        # Right side: a scrollable panel with the two sections
        optionsContent = QWidget()
        optionsLayout = QVBoxLayout()
        optionsLayout.setContentsMargins(8, 8, 8, 8)
        optionsLayout.setSpacing(8)
        optionsContent.setLayout(optionsLayout)

        self.optionsScroll = QScrollArea()
        self.optionsScroll.setWidgetResizable(True)
        self.optionsScroll.setFrameShape(FRAME_NO_FRAME)
        self.optionsScroll.setWidget(optionsContent)
        self.layout.addWidget(self.optionsScroll, 1)

        self.sequenceMusicGroup = self.create_sequence_music_frame()
        optionsLayout.addWidget(self.sequenceMusicGroup, 0)

        streamedMusicGroup = self.create_streamed_music_frame()
        optionsLayout.addWidget(streamedMusicGroup, 1)

        self.infoLabel = QLabel(text="")
        self.infoLabel.setAlignment(ALIGN_CENTER)
        optionsLayout.addWidget(self.infoLabel)

        self.preview = SequencePreview(self, self.preview_state_changed)
        self.audioOptionsEnabled = False

        self.toggle_import_options(False)


    # Create the "Sequence Music" section for editing an existing sequence
    def create_sequence_music_frame(self):
        group = QGroupBox("Sequence Music")
        groupLayout = QVBoxLayout()
        group.setLayout(groupLayout)

        grid = new_widget(groupLayout, QGridLayout, alignment=ALIGN_HCENTER)

        # Sequence name
        grid.addWidget(QLabel(text="Sequence name:"), 0, 0, alignment=ALIGN_RIGHT)
        self.seqMusicName = QLineEdit()
        self.seqMusicName.setText("")
        self.seqMusicName.setFixedWidth(170)
        grid.addWidget(self.seqMusicName, 0, 1, alignment=ALIGN_LEFT)

        # Sequence filename
        grid.addWidget(QLabel(text="Sequence filename:"), 1, 0, alignment=ALIGN_RIGHT)
        self.seqMusicFilename = QLineEdit()
        self.seqMusicFilename.setText("")
        self.seqMusicFilename.setFixedWidth(170)
        self.seqMusicFilename.textChanged.connect(lambda: self.sequence_filename_changed(self.seqMusicFilename.text()))
        grid.addWidget(self.seqMusicFilename, 1, 1, alignment=ALIGN_LEFT)

        # Soundbank name
        grid.addWidget(QLabel(text="Soundbank name:"), 2, 0, alignment=ALIGN_RIGHT)
        self.seqMusicBank = QComboBox()
        self.seqMusicBank.setFixedWidth(170)
        self.refresh_bank_names(self.seqMusicBank)
        grid.addWidget(self.seqMusicBank, 2, 1, alignment=ALIGN_LEFT)

        # Save changes
        self.saveSequenceButton = QPushButton(text="Save changes")
        self.saveSequenceButton.clicked.connect(self.save_sequence_changes)
        groupLayout.addWidget(self.saveSequenceButton, alignment=ALIGN_HCENTER)

        # Preview controls
        previewLayout = new_widget(groupLayout, QHBoxLayout)
        previewLayout.addStretch(1)
        previewLayout.addWidget(QLabel(text="Preview length:"))
        self.previewLength = QSpinBox()
        self.previewLength.setRange(1, 300)
        self.previewLength.setValue(20)
        self.previewLength.setSuffix(" s")
        previewLayout.addWidget(self.previewLength)
        previewLayout.addStretch(1)

        self.playButton = QPushButton(text="Play")
        self.playButton.clicked.connect(self.play_preview)
        previewLayout.addWidget(self.playButton)
        previewLayout.addStretch(1)

        self.stopButton = QPushButton(text="Stop")
        self.stopButton.clicked.connect(self.stop_preview)
        previewLayout.addWidget(self.stopButton)
        previewLayout.addStretch(1)

        return group


    # Create the "Streamed Music" section for importing a new sequence
    def create_streamed_music_frame(self):
        group = QGroupBox("Streamed Music")
        groupLayout = QVBoxLayout()
        group.setLayout(groupLayout)

        columns = QHBoxLayout()
        groupLayout.addLayout(columns)

        # Left: audio file and loop settings
        leftLayout = QVBoxLayout()
        columns.addLayout(leftLayout, 0)
        self.soundFrameWidgets = create_sound_frame(leftLayout, self.set_audio_file, True)
        leftLayout.addStretch(1)

        # Right: panning and names
        rightLayout = QVBoxLayout()
        columns.addLayout(rightLayout, 1)
        panningFrame = self.create_panning_frame(rightLayout)
        namesFrame = self.create_stream_names_frame(rightLayout)
        rightLayout.addStretch(1)

        # Import button
        importWidget, self.importButton = add_centered_button_to_layout(groupLayout, "Import!", self.import_pressed)
        self.streamMusicWidgets = (panningFrame, namesFrame, importWidget)

        return group


    # Create the frame with the names used when importing a streamed track
    def create_stream_names_frame(self, layout):
        nameFrame = QFrame()
        nameFrame.setFrameShape(FRAME_STYLED_PANEL)
        nameLayout = QVBoxLayout()
        nameFrame.setLayout(nameLayout)
        layout.addWidget(nameFrame)

        grid = new_widget(nameLayout, QGridLayout, alignment=ALIGN_HCENTER)

        # Sequence name
        grid.addWidget(QLabel(text="Sequence name:"), 0, 0, alignment=ALIGN_RIGHT)
        self.streamName = QLineEdit()
        self.streamName.setText("")
        self.streamName.setFixedWidth(170)
        grid.addWidget(self.streamName, 0, 1, alignment=ALIGN_LEFT)

        # Sequence filename
        grid.addWidget(QLabel(text="Sequence filename:"), 1, 0, alignment=ALIGN_RIGHT)
        self.streamFilename = QLineEdit()
        self.streamFilename.setText("")
        self.streamFilename.setFixedWidth(170)
        self.streamFilename.textChanged.connect(lambda: self.sequence_filename_changed(self.streamFilename.text()))
        grid.addWidget(self.streamFilename, 1, 1, alignment=ALIGN_LEFT)

        # Soundbank name
        grid.addWidget(QLabel(text="Soundbank name:"), 2, 0, alignment=ALIGN_RIGHT)
        self.streamBank = QComboBox()
        self.streamBank.setEditable(True)
        self.streamBank.setFixedWidth(170)
        self.refresh_bank_names(self.streamBank)
        grid.addWidget(self.streamBank, 2, 1, alignment=ALIGN_LEFT)

        # Sample name
        grid.addWidget(QLabel(text="Sample name:"), 3, 0, alignment=ALIGN_RIGHT)
        self.streamSampleName = QLineEdit()
        self.streamSampleName.setText("")
        self.streamSampleName.setFixedWidth(170)
        grid.addWidget(self.streamSampleName, 3, 1, alignment=ALIGN_LEFT)

        return nameFrame


    # Reload the list of existing sound banks in a combo box
    def refresh_bank_names(self, combo, selected=None):
        if selected is None:
            selected = combo.currentText()

        combo.blockSignals(True)
        combo.clear()
        combo.addItems(scan_all_soundbanks(self.decomp))
        combo.setCurrentText(selected)
        combo.blockSignals(False)


    # Create the frame for specifying panning for each channel
    def create_panning_frame(self, layout):
        panningFrame = QFrame()
        panningFrame.setFrameShape(FRAME_STYLED_PANEL)
        panningLayout = QVBoxLayout()
        panningFrame.setLayout(panningLayout)
        layout.addWidget(panningFrame)
        panningLayout.addWidget(QLabel(text="Panning:"))

        self.panningWidgetLayout = new_widget(panningLayout, QGridLayout)
        self.panningWidgetLayout.setVerticalSpacing(5)

        self.pans = []
        self.create_panning_row()

        return panningFrame


    # Create a new tab for the panning of an audio channel
    def create_panning_row(self):
        panningLayout = new_widget(self.panningWidgetLayout, QHBoxLayout)
        panningLayout.setContentsMargins(0, 0, 0, 0)

        panningLayout.addStretch(1)
        panningLayout.addWidget(QLabel(text="Channel %d:" % (len(self.pans) + 1)))
        panningLayout.addStretch(1)
        panningLabel = QLabel("Pan: 0")
        panningLayout.addWidget(panningLabel)

        panningSlider = QSlider(ORIENTATION_HORIZONTAL)
        panningSlider.setRange(-63, 63)
        panningSlider.setValue(0)
        panningSlider.setFixedWidth(150)
        panningSlider.valueChanged.connect(self.panning_changed)
        panningLayout.addWidget(panningSlider)
        panningLayout.addStretch(1)

        self.pans.append((panningLayout.parentWidget(), panningLabel, panningSlider))


    # Make the panning frame have the right number of rows
    def resize_panning_frame(self, size):
        while len(self.pans) > size:
            # Remove the last tab
            self.panningWidgetLayout.removeWidget(self.pans[-1][0])
            self.pans.pop()

        while len(self.pans) < size:
            self.create_panning_row()


    # Switch between having the import options enabled or disabled
    def toggle_import_options(self, enabled):
        self.audioOptionsEnabled = enabled
        self.update_enabled_state()


    # Enable the controls that apply to the current selection
    def update_enabled_state(self):
        existing = self.currentSeqId > 0
        self.sequenceMusicGroup.setEnabled(existing)

        for widget in self.streamMusicWidgets:
            widget.setEnabled(self.audioOptionsEnabled)

        if hasattr(self, "preview"):
            self.set_preview_buttons(self.preview.is_playing())


    def set_preview_buttons(self, playing):
        existing = self.currentSeqId > 0
        self.playButton.setEnabled(existing and not playing)
        self.stopButton.setEnabled(existing and playing)


    def preview_state_changed(self, playing):
        self.set_preview_buttons(playing)
        if not playing and self.infoLabel.text() == "Playing preview...":
            self.clear_info_message()


    # Import a sequence into decomp
    def import_pressed(self):
        try:
            loopBegin = validate_int(self.soundFrameWidgets.loopBegin.text(), "loop begin")
            loopEnd = validate_int(self.soundFrameWidgets.loopEnd.text(), "loop end")

            # Calculate array of panning values
            panning = []
            for _, _, slider in self.pans:
                panning.append(slider.value())

            # Determine which sequence ID to replace, or to add a new one
            if self.currentSeqId == 0:
                replace = None
            else:
                replace = str(self.currentSeqId)

            import_audio(self.decomp, self.chosenSamplePath, replace,
                    self.streamName.text(), self.streamFilename.text(), self.streamBank.currentText(), self.streamSampleName.text(),
                    self.soundFrameWidgets.doLoop.isChecked(), loopBegin, loopEnd, panning)

            if replace is None:
                # If not replacing, add a new sequence to the view and select it
                self.sequences.append((self.streamFilename.text(), self.streamName.text()))
                self.currentSeqId = len(self.sequences)
            else:
                # If replacing, change the text of the selected sequence in the view
                self.sequences[self.currentSeqId-1] = (self.streamFilename.text(), self.streamName.text())

            id = self.currentSeqId
            self.load_seq_list()
            self.currentSeqId = id
            self.seqList.setCurrentItem(self.seqList.topLevelItem(self.currentSeqId))
            self.refresh_bank_names(self.streamBank, self.streamBank.currentText())
            self.refresh_bank_names(self.seqMusicBank, self.seqMusicBank.currentText())
            self.set_info_message("Success!", COLOR_GREEN)
        except AudioManagerException as e:
            # Error encountered, echo the error message
            self.set_info_message("Error: " + str(e), COLOR_RED)


    def set_audio_file(self, path):
        try:
            path = select_sound_file(self.soundFrameWidgets, path)
        except AudioManagerException as e:
            # Invalid AIFF file
            self.streamName.setText("")
            self.streamFilename.setText("")
            self.streamBank.setCurrentText("")
            self.streamSampleName.setText("")
            self.toggle_import_options(False)
            self.set_info_message("Error: " + str(e), COLOR_RED)
            return
        self.clear_info_message()

        self.chosenSamplePath = path
        with sf.SoundFile(path) as snd:
            nchannels = snd.channels
        # Determine number of channels and initialise notebook for panning tabs
        self.resize_panning_frame(nchannels)
        if nchannels == 2:
            self.pans[0][2].setValue(-63)
            self.pans[1][2].setValue(63)
        else:
            for i in range(len(self.pans)):
                self.pans[i][2].setValue(0)

        self.panning_changed(None)

        # Initialise other data fields
        filename = os.path.splitext(os.path.basename(self.chosenSamplePath))[0].replace(' ', '_')
        self.streamName.setText("SEQ_%s" % filename.upper())
        # If a vanilla sequence, don't change the sequence filename to be safe
        if not (self.currentSeqId > 0 and self.currentSeqId <= 0x22):
            self.streamFilename.setText("%s" % filename.lower())

        self.streamBank.setCurrentText("%s" % filename.lower())
        self.streamSampleName.setText("%s" % filename.lower())

        # Enable all options
        self.toggle_import_options(True)


    # Update the pan value display when the slider is changed
    def panning_changed(self, *args):
        for _, label, slider in self.pans:
            label.setText("Pan: %d" % slider.value())


    # Update the warning message when a sequence filename is changed
    def sequence_filename_changed(self, text):
        if self.currentSeqId > 0 and self.currentSeqId <= 0x22:
            if self.sequences[self.currentSeqId-1][0] != text:
                self.set_info_message("Warning: Changing vanilla sequence filenames can cause build issues.", COLOR_ORANGE)
            else:
                self.clear_info_message()


    # When a new sequence is selected, update the fields of both sections
    def seqlist_selection_changed(self):
        id = int(self.seqList.currentIndex().row())
        if id == -1:
            self.currentSeqId = 0
            self.update_enabled_state()
            return

        self.currentSeqId = id

        # Stop a preview belonging to the previously selected sequence
        if hasattr(self, "preview"):
            self.preview.stop()

        if id != 0:
            key = "%02X_%s" % (id, self.sequences[id-1][0])
            name = self.sequences[id-1][1]
            filename = self.sequences[id-1][0]
            banks = get_sequence_banks(self.decomp, key)
            bank = banks[0] if banks else ""

            self.seqMusicName.setText(name)
            self.seqMusicFilename.setText(filename)
            self.seqMusicBank.setCurrentText(bank)

            self.streamName.setText(name)
            self.streamFilename.setText(filename)
            self.streamBank.setCurrentText(bank)
            self.streamSampleName.setText("")
        else:
            self.clear_info_message()
            self.seqMusicName.setText("")
            self.seqMusicFilename.setText("")
            self.seqMusicBank.setCurrentText("")
            if self.chosenSamplePath is not None:
                filename = os.path.splitext(os.path.basename(self.chosenSamplePath))[0].replace(' ', '_')
                self.streamName.setText("SEQ_%s" % filename.upper())
                self.streamFilename.setText("%s" % filename.lower())

        self.update_enabled_state()


    # Show the rendered preview of the selected sequence
    def play_preview(self):
        if self.currentSeqId <= 0:
            return

        key = "%02X_%s" % (self.currentSeqId, self.sequences[self.currentSeqId-1][0])
        seconds = self.previewLength.value()
        self.clear_info_message()
        self.set_info_message("Rendering preview...", COLOR_WHITE)

        QApplication.setOverrideCursor(WAIT_CURSOR)
        QApplication.processEvents()
        try:
            self.preview.play(self.decomp, key, seconds)
        except Exception as e:
            self.preview.stop()
            self.set_info_message("Error: " + str(e), COLOR_RED)
            self.update_enabled_state()
            return
        finally:
            QApplication.restoreOverrideCursor()

        self.set_info_message("Playing preview...", COLOR_GREEN)
        self.set_preview_buttons(True)


    def stop_preview(self):
        self.preview.stop()
        self.clear_info_message()
        self.update_enabled_state()


    # Rename the selected sequence and/or change its default sound bank
    def save_sequence_changes(self):
        id = self.currentSeqId
        if id <= 0:
            return

        try:
            self.clear_info_message()
            newFilename = self.seqMusicFilename.text().strip()
            newName = self.seqMusicName.text().strip()

            newKey = rename_sequence(self.decomp, id, newFilename, newName)

            bankName = self.seqMusicBank.currentText().strip()
            if bankName:
                set_sequence_primary_bank(self.decomp, newKey, bankName)

            self.sequences[id-1] = (newFilename, newName)
            self.load_seq_list()
            self.currentSeqId = id
            self.seqList.setCurrentItem(self.seqList.topLevelItem(id))
            self.refresh_bank_names(self.seqMusicBank, bankName)
            self.refresh_bank_names(self.streamBank, self.streamBank.currentText())
            self.set_info_message("Saved!", COLOR_GREEN)
        except AudioManagerException as e:
            self.set_info_message("Error: " + str(e), COLOR_RED)


    # Reload the sequence list widget
    def load_seq_list(self):
        self.seqList.blockSignals(True)
        self.seqList.clear()

        item = QTreeWidgetItem(self.seqList)
        item.setText(0, "Add new sequence...")

        for i, seq in enumerate(self.sequences):
            item = QTreeWidgetItem(self.seqList)
            item.setText(0, "0x%02X - %s" % (i+1,seq[0]))

        self.seqList.blockSignals(False)
