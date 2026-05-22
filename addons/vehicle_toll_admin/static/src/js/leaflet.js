function map () {
    var zoom =$('#companyzoom').val()
    var InputLat =$('.lat');
    var InputLng =$('.lng');
    InputLat.attr('readonly', true);
    InputLng.attr('readonly', true);
    var valInputLat =InputLat.val();
    var valInputLng =InputLng.val();
    var lat  = valInputLat == '' ? '9.5411662169896': valInputLat   //$('.companylat')[0].innerText.replace(',','.');
    var lng  = valInputLng == '' ?  '-68.26904296875001' : valInputLng //$('.companylng')[0].innerText.replace(',','.');
    var osmUrl = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    osmAttrib = '&copy; <a href="http://openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    osm = L.tileLayer(osmUrl, {maxZoom: 18, attribution: osmAttrib, minZoom:6});
    var map = L.map('map').setView([lat,lng], zoom).addLayer(osm);
    setTimeout(function () { map.invalidateSize() }, 800);
    var customIcon = L.icon({
        iconUrl: '/vehicle_toll_admin/static/src/depends/leaflet/images/marker-icon.png',
        iconSize: [38, 95],
        iconAnchor: [22, 94],
        popupAnchor: [-3, -76],
        shadowUrl: '/vehicle_toll_admin/static/src/depends/leaflet/images/marker-shadow.png',
        shadowSize: [68, 95],
        shadowAnchor: [22, 94]
    });
    var coordinatesMarker=[lat, lng]
    var optionMarker={draggable: false,icon:customIcon}
    if (valInputLat && valInputLng){
        coordinatesMarker=[valInputLat, valInputLng]
        coordinatesPopup=[parseFloat(valInputLat)+0.001, valInputLng]
    }
    markerClick=L.marker(coordinatesMarker,optionMarker);
    markerClick.addTo(map);

    // var popup = L.popup()
    // .setLatLng(coordinatesPopup)
    // .openOn(map);
    markerClick.on('move', function(e) {
        InputLat.val(e.latlng.lat);
        InputLng.val(e.latlng.lng); 
    });
    map.on('click', function(e) {
        InputLat.val(e.latlng.lat).focus().change();
        InputLng.val(e.latlng.lng).focus().change();
        map.removeLayer(markerClick)
        markerClick=L.marker([e.latlng.lat,e.latlng.lng]).addTo(map);
        markerClick.on('move', function(e) {
            InputLat.val(e.latlng.lat);
            InputLng.val(e.latlng.lng); 
        });
    });
}
map()