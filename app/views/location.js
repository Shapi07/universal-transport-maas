export default function ({parentElement, data, setStateValue}) {
  const button = parentElement.querySelector("button");
  const status = parentElement.querySelector("span");
  button.textContent = data.label;
  button.onclick = () => {
    const finish = value => {
      button.disabled = false;
      status.textContent = "";
      setStateValue("location", value);
    };
    if (!window.isSecureContext || !navigator.geolocation) {
      finish({error: true});
      return;
    }
    button.disabled = true;
    status.textContent = data.wait;
    navigator.geolocation.getCurrentPosition(
      ({coords}) => finish({pos: [coords.longitude, coords.latitude], accuracy: Math.ceil(coords.accuracy)}),
      () => finish({error: true}),
      {timeout: 10000, maximumAge: 0, enableHighAccuracy: true}
    );
  };
}
