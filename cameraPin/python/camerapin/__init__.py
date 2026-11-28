# DISCLAIMER: Claude ENTIRELY wrote this, and all the credit for the code goes
# to him. I'm not taking credit for it at all, I just had the idea, gave
# instructions, and mainly complained. Same story as Ghost
# (https://github.com/romeocostaud/Houdini-LOP-Ghost): a bothering gap in
# Solaris. Houdini can already pin a camera to the viewport camera list
# natively, but only the one you are already looking through, with no list of
# the scene's cameras and nowhere to manage them. So this is my approach: a
# window with every camera of the scene and a search field, a button to pin
# the ones I pick, a cross to take them out again, plus a Pin All and a
# cleanup. Several times I said "no, not like that". Then it worked.
#
# Fork it, mod it, reuse it, I don't mind. Found a bug? Tell me, or better,
# break it on purpose and prove you're smarter than the AI.

__version__ = "1.0.0"
