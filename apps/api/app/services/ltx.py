"""Pin a shot's first and last picture in the LTX workflow."""


def node(kind: str, **inputs) -> dict:
    return {"class_type": kind, "inputs": inputs}


def add_frames(workflow: dict, start: str | None, end: str | None, width: int, height: int) -> dict:
    """Guide both sampling passes with the uploaded start and end images.

    The first pass (nodes 9-18) is at half size, the second (19-24) at full size.
    """
    for key, filename in (("40", start), ("50", end)):
        if not filename:
            continue
        base = int(key)
        workflow[str(base)] = node("LoadImage", image=filename)
        workflow[str(base + 1)] = node(
            "ImageScale", image=[str(base), 0], upscale_method="lanczos",
            width=width, height=height, crop="center",
        )
        workflow[str(base + 2)] = node("LTXVPreprocess", image=[str(base + 1), 0], img_compression=18)

    if start:
        workflow["60"] = node("LTXVImgToVideoInplace", vae=["3", 0], image=["42", 0],
                              latent=["9", 0], strength=0.7, bypass=False)
        workflow["61"] = node("LTXVImgToVideoInplace", vae=["3", 0], image=["42", 0],
                              latent=["18", 0], strength=1.0, bypass=False)
        workflow["11"]["inputs"]["video_latent"] = ["60", 0]
        workflow["19"]["inputs"]["video_latent"] = ["61", 0]

    if end:
        # The guide adds frames to the latent, which are cropped off after sampling.
        for guide, crop, concat, guider, separate in (
            ("70", "71", "11", "15", "17"), ("80", "81", "19", "22", "24"),
        ):
            workflow[guide] = node(
                "LTXVAddGuide", positive=["8", 0], negative=["8", 1], vae=["3", 0],
                latent=workflow[concat]["inputs"]["video_latent"], image=["52", 0],
                frame_idx=-1, strength=0.7,
            )
            workflow[concat]["inputs"]["video_latent"] = [guide, 2]
            workflow[guider]["inputs"]["positive"] = [guide, 0]
            workflow[guider]["inputs"]["negative"] = [guide, 1]
            workflow[crop] = node("LTXVCropGuides", positive=[guide, 0], negative=[guide, 1],
                                  latent=[separate, 0])
        workflow["18"]["inputs"]["samples"] = ["71", 2]
        workflow["25"]["inputs"]["samples"] = ["81", 2]
    return workflow
