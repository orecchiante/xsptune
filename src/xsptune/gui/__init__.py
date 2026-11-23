"""Graphical interface (Qt for Python). Start it with ``xsptune gui`` or ``xsptune-gui``.

The GUI is a thin layer over the same modules the command line uses: ``edits`` for offline changes
and ``operations`` for everything that touches the speaker. Backup and apply also run in the GUI
process; only XSPtune's USB helper is started with administrator rights; see :mod:`.runner`.
"""
